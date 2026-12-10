"""Copies modules into another project without overwriting its files."""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any

from agentkit.adapters import ConflictError, conflicts, render, sync, write


def _manifest(source: Path) -> dict[str, Any]:
    return tomllib.loads((source / "agentkit.toml").read_text(encoding="utf-8"))


def modules(source: Path) -> dict[str, Any]:
    result: dict[str, Any] = _manifest(source)["modules"]
    return result


def resolve(available: dict[str, Any], selected: list[str]) -> list[str]:
    """Return the selected modules and everything they require, requirements first."""
    order: list[str] = []

    def visit(name: str) -> None:
        if name not in available:
            raise ValueError(f"unknown module '{name}', available: {', '.join(available)}")
        for required in available[name]["requires"]:
            visit(required)
        if name not in order:
            order.append(name)

    for name in selected:
        visit(name)
    return order


def collect(source: Path, names: list[str]) -> dict[str, str]:
    files: dict[str, str] = {}
    available = modules(source)
    for name in names:
        for target, origin in available[name]["files"].items():
            path = source / origin
            if path.is_file():
                files[target] = path.read_text(encoding="utf-8")
                continue
            for item in sorted(path.rglob("*")):
                if item.is_file() and "__pycache__" not in item.parts:
                    key = f"{target}/{item.relative_to(path).as_posix()}"
                    files[key] = item.read_text(encoding="utf-8")
    return files


def install(source: Path, target: Path, selected: list[str], staging: Path) -> list[str]:
    """Install modules and return all module files. Nothing is written if a file conflicts."""
    if not target.is_dir():
        raise ValueError(f"target directory does not exist: {target}")
    files = collect(source, resolve(modules(source), selected))
    for name in _manifest(source)["project_owned"]:
        if name in files and (target / name).exists():
            files[name] = (target / name).read_text(encoding="utf-8")
    # Render in an empty directory first, so that conflicts in generated files also surface early.
    for name, content in files.items():
        write(staging / name, content)
    if blocked := conflicts(target, files | render(staging)):
        raise ConflictError("\n".join(blocked))
    for name, content in files.items():
        write(target / name, content)
    sync(target)
    return sorted(files)
