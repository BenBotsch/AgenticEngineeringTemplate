"""Renders the tool-specific files from `.agents/` and `data/tools.toml`."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from agentkit import claude_settings
from agentkit.frontmatter import parse
from agentkit.landscape import render_comparison

LOCK = ".agents/generated.json"
GUARD = ".agents/hooks/guard.py"
# Runs through a git alias because git starts it in the repository root with the same syntax in
# sh, cmd and PowerShell. A relative path alone breaks when Codex starts in a subdirectory.
CODEX_GUARD = f'git -c "alias.agent-guard=!uv run --no-project python {GUARD}" agent-guard'


class ConflictError(Exception):
    """Raised before writing when existing files would be overwritten."""


def to_json(value: Any) -> str:
    return json.dumps(value, indent=2, ensure_ascii=False) + "\n"


def _skills(root: Path) -> dict[str, str]:
    source = root / ".agents/skills"
    return {
        f".claude/skills/{path.relative_to(source).as_posix()}": path.read_text(encoding="utf-8")
        for path in sorted(source.rglob("*"))
        if path.is_file() and "__pycache__" not in path.parts
    }


def _roles(root: Path) -> dict[str, str]:
    files: dict[str, str] = {}
    for path in sorted((root / ".agents/roles").glob("*.md")):
        meta, body = parse(path.read_text(encoding="utf-8"))
        name, description = meta["name"], meta["description"]
        if meta.get("access") not in {"read-only", "write"}:
            raise ValueError(f"{path.name}: access must be 'read-only' or 'write'")
        # Claude Code enforces the limit. Codex agents inherit the permissions of the session.
        limit = (
            "tools: Read, Grep, Glob" if meta["access"] == "read-only" else "isolation: worktree"
        )
        files[f".claude/agents/{name}.md"] = (
            f"---\nname: {name}\ndescription: {json.dumps(description, ensure_ascii=False)}\n"
            f"{limit}\n---\n\n{body}"
        )
        # A JSON string is a valid TOML basic string.
        fields = {"name": name, "description": description, "developer_instructions": body}
        files[f".codex/agents/{name}.toml"] = "".join(
            f"{key} = {json.dumps(value, ensure_ascii=False)}\n" for key, value in fields.items()
        )
    return files


def _guard(root: Path) -> dict[str, str]:
    if not (root / GUARD).exists():
        return {}
    policy = json.loads((root / ".agents/policy.json").read_text(encoding="utf-8"))
    commands: list[list[str]] = policy["ask_commands"]
    claude_hook = {
        "type": "command",
        "command": "uv",
        "args": ["run", "--no-project", "python", f"${{CLAUDE_PROJECT_DIR}}/{GUARD}"],
        "timeout": 30,
        "onFailure": "block",
    }
    codex_hook = {"type": "command", "command": CODEX_GUARD, "timeout": 30}
    ask = [f"{shell}({' '.join(c)} *)" for c in commands for shell in ("Bash", "PowerShell")]
    secrets = [f"Read(**/{pattern})" for pattern in policy["secret_paths"] if pattern != ".env.*"]
    rules = "".join(
        f'prefix_rule(pattern = {json.dumps(c)}, decision = "prompt")\n' for c in commands
    )
    source = root / claude_settings.SOURCE
    own = {}
    if source.exists():
        text = source.read_text(encoding="utf-8-sig")
        own = claude_settings.parse(text, claude_settings.SOURCE)
    settings = {
        "permissions": {"ask": ask, "deny": secrets},
        "hooks": {
            "PreToolUse": [
                {"matcher": "Bash|PowerShell|Edit|Write|NotebookEdit", "hooks": [claude_hook]}
            ]
        },
    }
    return {
        ".claude/settings.json": to_json(claude_settings.merge(own, settings, GUARD)),
        ".codex/config.toml": (
            'sandbox_mode = "workspace-write"\napproval_policy = "on-request"\n\n'
            "[agents]\nmax_concurrent_threads_per_session = 3\n"
        ),
        ".codex/hooks.json": to_json(
            {"hooks": {"PreToolUse": [{"matcher": "Bash|apply_patch", "hooks": [codex_hook]}]}}
        ),
        ".codex/rules/default.rules": rules,
    }


def render(root: Path) -> dict[str, str]:
    """Return the content of every generated file by its path relative to the root."""
    files = _skills(root) | _roles(root) | _guard(root)
    if (root / "AGENTS.md").exists():
        files[".gemini/settings.json"] = to_json({"context": {"fileName": ["AGENTS.md"]}})
    if (root / "data/tools.toml").exists():
        files["docs/tool-comparison.md"] = render_comparison(root / "data/tools.toml")
    return dict(sorted(files.items()))


def require_inside(root: Path, entry: str, origin: str) -> None:
    """Reject a listed path that would lead out of the project."""
    if not (root / entry).resolve().is_relative_to(root.resolve()):
        raise ValueError(f"{origin} points outside the project: {entry}")


def _locked(root: Path) -> list[str]:
    path = root / LOCK
    if not path.exists():
        return []
    entries = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(entries, list) or not all(isinstance(entry, str) for entry in entries):
        raise ValueError(f"{LOCK} must be a list of paths")
    for entry in entries:
        require_inside(root, entry, LOCK)
    return entries


def _same(path: Path, content: str) -> bool:
    return path.is_file() and path.read_text(encoding="utf-8") == content


def drift(root: Path, files: dict[str, str] | None = None) -> list[str]:
    """Return every generated path that is missing, changed or no longer rendered."""
    files, locked = render(root) if files is None else files, _locked(root)
    changed = {name for name, content in files.items() if not _same(root / name, content)}
    return sorted(changed | (set(files) ^ set(locked)))


def conflicts(root: Path, files: dict[str, str]) -> list[str]:
    """Return existing files with other content that agentkit did not generate."""
    locked = set(_locked(root))
    return [
        name
        for name, content in files.items()
        if name not in locked and (root / name).exists() and not _same(root / name, content)
    ]


def write(path: Path, content: str) -> None:
    """Write a file so that an interrupted run leaves the old content, not a partial file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    try:
        temporary.write_text(content, encoding="utf-8", newline="\n")
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def sync(root: Path) -> list[str]:
    """Write all generated files, remove obsolete ones and return the changed paths."""
    files, changed = render(root), drift(root)
    if blocked := conflicts(root, files):
        raise ConflictError("\n".join(blocked))
    for name in set(_locked(root)) - set(files):
        (root / name).unlink(missing_ok=True)
    for name in changed:
        if name in files:
            write(root / name, files[name])
    write(root / LOCK, to_json(list(files)))
    return changed
