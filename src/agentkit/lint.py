"""Checks instructions, skills and roles."""

from __future__ import annotations

import re
from pathlib import Path

from agentkit.frontmatter import parse

MAX_INSTRUCTION_LINES = 80
MAX_SKILL_LINES = 200
NAME = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")


def _check_meta(path: Path, expected_name: str) -> list[str]:
    try:
        meta, _ = parse(path.read_text(encoding="utf-8"))
    except ValueError as error:
        return [str(error)]
    problems = []
    name, description = meta.get("name", ""), meta.get("description", "")
    if name != expected_name or not NAME.fullmatch(name) or len(name) > 64:
        problems.append(f"name must be '{expected_name}' in lower case with single hyphens")
    if not 1 <= len(description) <= 1024:
        problems.append("description must have 1 to 1024 characters")
    elif "Use " not in description:
        problems.append("description must say when to use it")
    if path.parent.name == "roles" and meta.get("access") not in {"read-only", "write"}:
        problems.append("access must be 'read-only' or 'write'")
    return problems


def lint(root: Path) -> list[str]:
    """Return one message per problem."""
    problems: list[str] = []
    instructions = root / "AGENTS.md"
    if not instructions.exists():
        problems.append("AGENTS.md: file is missing")
    else:
        text = instructions.read_text(encoding="utf-8")
        if (count := len(text.splitlines())) > MAX_INSTRUCTION_LINES:
            problems.append(f"AGENTS.md: {count} lines, limit is {MAX_INSTRUCTION_LINES}")
        if "TODO" in text:
            problems.append("AGENTS.md: replace the TODO entries")
        claude = root / "CLAUDE.md"
        if claude.exists() and "@AGENTS.md" not in claude.read_text(encoding="utf-8").split():
            problems.append("CLAUDE.md: must import @AGENTS.md, because it hides AGENTS.md")
    skills = root / ".agents/skills"
    for folder in sorted(skills.iterdir()) if skills.exists() else []:
        path = folder / "SKILL.md"
        if not path.exists():
            problems.append(f"{folder.name}: SKILL.md is missing")
            continue
        found = _check_meta(path, folder.name)
        if len(path.read_text(encoding="utf-8").splitlines()) > MAX_SKILL_LINES:
            found.append(f"more than {MAX_SKILL_LINES} lines, move details to references/")
        problems += [f"{path.relative_to(root).as_posix()}: {problem}" for problem in found]
    for path in sorted((root / ".agents/roles").glob("*.md")):
        problems += [
            f"{path.relative_to(root).as_posix()}: {problem}"
            for problem in _check_meta(path, path.stem)
        ]
    return problems
