import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).parents[1]
SCRIPT = ROOT / ".agents/checks/pr_check.py"
spec = importlib.util.spec_from_file_location("pr_check", SCRIPT)
assert spec and spec.loader
pr_check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pr_check)

POLICY = {"max_changed_lines": 400, "exempt_authors": ["dependabot[bot]"]}
TEMPLATE = (ROOT / ".github/pull_request_template.md").read_text(encoding="utf-8")
FILLED = TEMPLATE.replace("-->\n", "-->\nText\n").replace("[ ]", "[x]")


def pull_request(body: str | None, size: int = 10, login: str = "dev") -> dict[str, Any]:
    return {"user": {"login": login}, "body": body, "additions": size, "deletions": 0}


@pytest.mark.parametrize("body", [FILLED, FILLED.replace("\n", "\r\n")])
def test_accepts_filled_template(body: str) -> None:
    assert pr_check.check(pull_request(body), POLICY) == []


@pytest.mark.parametrize("body", [None, "", TEMPLATE])
def test_rejects_empty_template(body: str | None) -> None:
    assert len(pr_check.check(pull_request(body), POLICY)) == 5


def test_large_change_needs_justification() -> None:
    assert pr_check.check(pull_request(FILLED, 400), POLICY) == []
    assert len(pr_check.check(pull_request(FILLED, 401), POLICY)) == 1
    body = FILLED + "\n## Size justification\n\nGenerated files.\n"
    assert pr_check.check(pull_request(body, 401), POLICY) == []


def test_only_listed_bots_are_exempt() -> None:
    assert pr_check.check(pull_request("", login="dependabot[bot]"), POLICY) == []
    assert pr_check.check(pull_request("", login="some-agent[bot]"), POLICY)


def test_reads_event_file(tmp_path: Path) -> None:
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"pull_request": pull_request("")}), encoding="utf-8")
    env = os.environ | {"GITHUB_EVENT_PATH": str(event)}
    result = subprocess.run([sys.executable, SCRIPT], env=env, capture_output=True, check=False)
    assert result.returncode == 1
    assert result.stdout.count(b"::error") == 5


def run_script(tmp_path: Path, body: str, confirmation: str) -> subprocess.CompletedProcess[bytes]:
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"pull_request": pull_request(body)}), encoding="utf-8")
    env = os.environ | {"GITHUB_EVENT_PATH": str(event), "PR_CONFIRMATION": confirmation}
    return subprocess.run([sys.executable, SCRIPT], env=env, capture_output=True, check=False)


@pytest.mark.parametrize(("confirmation", "code"), [("", 1), ("WARN", 1), ("warn", 0)])
def test_only_warn_relaxes_a_missing_confirmation(
    tmp_path: Path, confirmation: str, code: int
) -> None:
    result = run_script(tmp_path, FILLED.replace("[x]", "[ ]"), confirmation)
    assert result.returncode == code
    assert result.stdout.count(b"::warning") == (1 if code == 0 else 0)


def test_warn_keeps_other_problems_as_errors(tmp_path: Path) -> None:
    result = run_script(tmp_path, "", "warn")
    assert result.returncode == 1
    assert result.stdout.count(b"::error") == 4
    assert result.stdout.count(b"::warning") == 1
