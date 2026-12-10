"""Renders the tool comparison and reports entries whose sources need a new check."""

from __future__ import annotations

import tomllib
from datetime import date
from pathlib import Path
from typing import Any

HEADER = """# Tool comparison

<!-- Generated from data/tools.toml by `agentkit sync`. Do not edit. -->

Each cell states what the linked primary source said on the check date. These tools change within
weeks, so `agentkit check --max-age-days 90` fails when an entry gets too old.
"""


def load(path: Path) -> dict[str, Any]:
    return tomllib.loads(path.read_text(encoding="utf-8"))


def render_comparison(path: Path) -> str:
    """Return the comparison as Markdown."""
    data = load(path)
    agents, aspects = data["agents"], data["aspects"]
    lines = [HEADER, "## Coding agents", ""]
    lines.append("| Aspect | " + " | ".join(a["name"] for a in agents) + " |")
    lines.append("|---|" + "---|" * len(agents))
    for key, label in aspects.items():
        lines.append(f"| {label} | " + " | ".join(a.get(key, "not checked") for a in agents) + " |")
    lines += ["", "## Orchestration and automation", "", "| Tool | What it adds | Watch out for |"]
    lines.append("|---|---|---|")
    lines += [f"| {t['name']} | {t['adds']} | {t['caution']} |" for t in data["orchestration"]]
    lines += ["", "## Sources", "", "| Tool | Checked | Sources |", "|---|---|---|"]
    for tool in agents + data["orchestration"]:
        links = ", ".join(f"[{index}]({url})" for index, url in enumerate(tool["sources"], 1))
        lines.append(f"| {tool['name']} | {tool['checked']} | {links} |")
    return "\n".join(lines) + "\n"


def stale(path: Path, max_age_days: int, today: date) -> list[str]:
    """Return a message for each entry checked more than `max_age_days` ago."""
    data = load(path)
    return [
        f"{tool['name']} was last checked on {tool['checked']}"
        for tool in data["agents"] + data["orchestration"]
        if (today - tool["checked"]).days > max_age_days
    ]
