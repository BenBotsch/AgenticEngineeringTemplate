"""Copies modules into another project and updates them without overwriting its changes."""

from __future__ import annotations

import hashlib
import json
import shutil
import tomllib
from collections.abc import Collection
from pathlib import Path
from typing import Any

from agentkit import claude_settings
from agentkit.adapters import (
    ConflictError,
    conflicts,
    drift,
    render,
    require_inside,
    sync,
    to_json,
    write,
)

# What was installed, so that a later run can tell its own changes from those of the project.
RECORD = ".agents/installed.json"
POLICY = ".agents/policy.json"
SETTINGS = ".claude/settings.json"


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
    target: Path, files: dict[str, str], recorded: dict[str, str], keep: Collection[str]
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
        if name in keep or recorded.get(name) == _digest(new):
            report.append(f"kept {name} (changed in this project)")
        elif current == recorded.get(name):
            writes[name] = new
            report.append(f"updated {name}")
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


def _policy_notes(template: str, own: str) -> list[str]:
    """Name what the template's policy has and the project's lacks. Neither file changes."""
    theirs, ours = json.loads(template), json.loads(own)
    if not isinstance(ours, dict):
        raise ValueError(f"{POLICY} must be an object")
    notes: list[str] = []
    for key, value in theirs.items():
        if key not in ours:
            notes.append(f"note: {POLICY} has no '{key}', the template has one")
        elif isinstance(value, list) and key != "protected_branches":  # Differs by project.
            present = ours[key] if isinstance(ours[key], list) else []
            notes += [
                f"note: the template also lists {json.dumps(entry)} in '{key}' of {POLICY}"
                for entry in value
                if entry not in present
            ]
    return notes


def _mirror(target: Path, staging: Path, writes: dict[str, str], removes: list[str]) -> None:
    """Put everything that sync will read, as it will be after the run, into an empty directory."""
    if (target / ".agents").is_dir():
        ignore = shutil.ignore_patterns("__pycache__")
        shutil.copytree(target / ".agents", staging / ".agents", ignore=ignore)
    for name in ("AGENTS.md", "data/tools.toml"):
        if (target / name).exists():
            write(staging / name, (target / name).read_text(encoding="utf-8"))
    for name, content in writes.items():
        write(staging / name, content)
    for name in removes:
        (staging / name).unlink(missing_ok=True)


def _settings_to_move(target: Path, rendered: dict[str, str]) -> str | None:
    """Return the project's own Claude Code settings if they must become a source."""
    if SETTINGS not in conflicts(target, rendered):
        return None
    own = (target / SETTINGS).read_text(encoding="utf-8-sig")
    source = target / claude_settings.SOURCE
    if source.exists() and source.read_text(encoding="utf-8-sig") != own:
        return None  # Two different versions, so a human decides.
    claude_settings.parse(own, SETTINGS)
    return own


def install(
    source: Path,
    target: Path,
    selected: list[str],
    staging: Path,
    keep: Collection[str] = (),
    dry_run: bool = False,
) -> list[str]:
    """Install or update modules and return what changed. A conflict writes nothing."""
    if not target.is_dir():
        raise ValueError(f"target directory does not exist: {target}")
    manifest = _manifest(source)
    available = manifest["modules"]
    installed, recorded = _load_record(target)
    # A module that the template no longer has drops out, and its unchanged files with it.
    names = resolve(available, [n for n in installed if n in available] + selected)
    if not names:
        raise ValueError("nothing is installed here yet, pass --modules")
    files = collect(source, names)
    owned = {name: files.pop(name) for name in manifest["project_owned"] if name in files}
    # A file that the template hands over to the project must not count as removed.
    recorded = {name: digest for name, digest in recorded.items() if name not in owned}
    keep = {name.replace("\\", "/") for name in keep}
    if unknown := sorted(n for n in keep if n not in files or not (target / n).exists()):
        raise ValueError(f"--keep takes module files of this project, not: {', '.join(unknown)}")
    writes, removes, report, blocked = _compare(target, files, recorded, keep)
    for name, content in owned.items():  # Only ever written when missing.
        if not (target / name).exists():
            writes[name] = content
            report.append(f"added {name}")
    if POLICY in owned and (target / POLICY).exists():
        report += _policy_notes(owned[POLICY], (target / POLICY).read_text(encoding="utf-8"))
    _mirror(target, staging, writes, removes)
    rendered = render(staging)
    if moved := _settings_to_move(target, rendered):
        writes[claude_settings.SOURCE] = moved
        write(staging / claude_settings.SOURCE, moved)
        rendered = render(staging)
        removes.append(SETTINGS)  # sync writes it anew.
        report.append(f"moved {SETTINGS} to {claude_settings.SOURCE}")
    if blocked:
        blocked.append("Pass --keep <file> to keep your version of a module file.")
    if blocked := [n for n in conflicts(target, rendered) if n not in removes] + blocked:
        raise ConflictError("\n".join(blocked))
    if dry_run:
        return report + [f"synced {name}" for name in drift(target, rendered)]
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
