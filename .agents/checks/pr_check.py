"""Checks that a pull request states its intent, evidence, risk and accountable human.

Runs in GitHub Actions and reads the event file, so that text from the pull request never reaches a
shell. Uses only the standard library.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any

REQUIRED = ("Intent", "Evidence", "Risk", "Agent involvement")
UNCONFIRMED = "No human has confirmed having read every changed line."
ACCOUNTABLE = re.compile(r"^\s*[-*] \[[xX]\] I have read every changed line", re.MULTILINE)


def sections(body: str) -> dict[str, str]:
    """Map each level-two heading to its text without HTML comments."""
    body = re.sub(r"<!--.*?(?:-->|\Z)", "", body.replace("\r\n", "\n"), flags=re.DOTALL)
    parts = re.split(r"^## +(.+?) *$", body, flags=re.MULTILINE)
    return {
        title.lower(): text.strip() for title, text in zip(parts[1::2], parts[2::2], strict=True)
    }


def check(pull_request: dict[str, Any], policy: dict[str, Any]) -> list[str]:
    """Return one message per problem."""
    if pull_request["user"]["login"] in policy["exempt_authors"]:
        return []
    found = sections(pull_request["body"] or "")
    problems = [
        f"Section '{name}' is missing or empty." for name in REQUIRED if not found.get(name.lower())
    ]
    if not ACCOUNTABLE.search(found.get("accountability", "")):
        problems.append(UNCONFIRMED)
    size, limit = pull_request["additions"] + pull_request["deletions"], policy["max_changed_lines"]
    if size > limit and not found.get("size justification"):
        problems.append(
            f"{size} changed lines exceed {limit}. Split the change or add 'Size justification'."
        )
    return problems


def main() -> int:
    root = Path(__file__).resolve().parents[2]
    policy = json.loads((root / ".agents/policy.json").read_text(encoding="utf-8"))
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    problems = check(event["pull_request"], policy["pull_request"])
    # Only the exact value "warn" loosens the rule. The other problems stay errors.
    warn = os.environ.get("PR_CONFIRMATION") == "warn"
    failed = False
    for problem in problems:
        level = "warning" if warn and problem == UNCONFIRMED else "error"
        failed = failed or level == "error"
        print(f"::{level} title=Pull request::{problem}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
