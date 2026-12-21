"""Copies modules into another project and updates them without overwriting its changes."""

from __future__ import annotations

import hashlib
import json
import tomllib
from pathlib import Path
from typing import Any

from agentkit.adapters import (
    ConflictError,
    conflicts,
    render,
    require_inside,
    sync,
    to_json,
    write,
)

# What was installed, so that a later run can tell its own changes from those of the project.
RECORD = ".agents/installed.json"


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


def _digest(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def _load_record(target: Path) -> tuple[list[str], dict[str, str]]:
    """Return the modules and file hashes of an earlier installation."""
    path = target / RECORD
    if not path.exists():
        return [], {}
    match json.loads(path.read_text(encoding="utf-8")):
        case {"modules": list(names), "files": dict(files)} if all(
            isinstance(value, str) for value in [*names, *files.values()]
        ):
            for name in files:  # Listed files may be deleted.
                require_inside(target, name, RECORD)
            return names, files
    raise ValueError(f"{RECORD} has an unexpected format")


def _compare(
    target: Path, files: dict[str, str], recorded: dict[str, str]
) -> tuple[dict[str, str], list[str], list[str], list[str]]:
    """Compare the new module files with the project.

    Returns the files to write, the files to delete, one line per noteworthy file and the files
    that both the template and the project have changed.
    """
    writes: dict[str, str] = {}
    removes: list[str] = []
    report: list[str] = []
    blocked: list[str] = []
    for name, new in sorted(files.items()):
        path = target / name
        if not path.exists():
            writes[name] = new
            report.append(f"{'restored' if name in recorded else 'added'} {name}")
            continue
        current = _digest(path.read_text(encoding="utf-8"))
        if current == _digest(new):
            continue
        if current == recorded.get(name):
            writes[name] = new
            report.append(f"updated {name}")
        elif recorded.get(name) == _digest(new):
            report.append(f"kept {name} (changed in this project)")
        else:
            blocked.append(name)
    for name in sorted(set(recorded) - set(files)):
        path = target / name
        if not path.exists():
            continue
        if _digest(path.read_text(encoding="utf-8")) == recorded[name]:
            removes.append(name)
            report.append(f"removed {name}")
        else:
            report.append(f"kept {name} (changed in this project, no longer in the template)")
    return writes, removes, report, blocked


def install(source: Path, target: Path, selected: list[str], staging: Path) -> list[str]:
    """Install or update modules and return what changed. A conflict writes nothing."""
    if not target.is_dir():
        raise ValueError(f"target directory does not exist: {target}")
    manifest = _manifest(source)
    available = manifest["modules"]
    installed, recorded = _load_record(target)
    # A module that the template no longer has drops out, and its unchanged files with it.
    names = resolve(available, [n for n in installed if n in available] + selected)
    files = collect(source, names)
    owned = {name: files.pop(name) for name in manifest["project_owned"] if name in files}
    # A file that the template hands over to the project must not count as removed.
    recorded = {name: digest for name, digest in recorded.items() if name not in owned}
    writes, removes, report, blocked = _compare(target, files, recorded)
    for name, content in owned.items():  # Only ever written when missing.
        if not (target / name).exists():
            writes[name] = content
            report.append(f"added {name}")
    # Render what the project will contain in an empty directory, so that conflicts in generated
    # files also surface early.
    for name in files | owned:
        content = writes[name] if name in writes else (target / name).read_text(encoding="utf-8")
        write(staging / name, content)
    blocked += conflicts(target, render(staging))
    if blocked:
        raise ConflictError("\n".join(blocked))
    version = tomllib.loads((source / "pyproject.toml").read_text(encoding="utf-8"))
    record = {
        "version": version["project"]["version"],
        "modules": names,
        "files": {name: _digest(content) for name, content in sorted(files.items())},
    }
    for name, content in writes.items():
        write(target / name, content)
    for name in removes:
        (target / name).unlink()
    write(target / RECORD, to_json(record))
    return report + [f"synced {name}" for name in sync(target)]
