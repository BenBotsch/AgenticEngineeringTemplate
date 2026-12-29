"""Tests the workflow that checks an installed project in its own CI."""

import json
import os
import re
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from agentkit.cli import main

ROOT = Path(__file__).parents[1]
WORKFLOW = ".github/workflows/sync-check.yml"
PINS = re.compile(r"uses: (\S+@[0-9a-f]{40} # \S+)")


@pytest.fixture
def project(tmp_path: Path) -> Path:
    target = tmp_path / "project"
    target.mkdir()
    modules = "sync-check,skills,guard"
    assert main(["--root", str(ROOT), "install", str(target), "--modules", modules]) == 0
    (target / "AGENTS.md").write_text("# Own rules\n", encoding="utf-8")
    return target


def read_version(project: Path) -> tuple[subprocess.CompletedProcess[str], str]:
    """Run the workflow step that reads the version and return its result and output."""
    workflow = (project / WORKFLOW).read_text(encoding="utf-8")
    script = workflow.split("        run: |\n")[1].split("      - run:")[0]
    output = project / "output"
    result = subprocess.run(
        [sys.executable, "-c", textwrap.dedent(script)],
        cwd=project,
        env=os.environ | {"GITHUB_OUTPUT": str(output)},
        capture_output=True,
        text=True,
    )
    return result, output.read_text(encoding="utf-8") if output.exists() else ""


def test_check_passes_after_the_installation(project: Path) -> None:
    assert main(["--root", str(project), "check"]) == 0


@pytest.mark.parametrize(
    "name", [".agents/skills/handoff/SKILL.md", ".claude/skills/handoff/SKILL.md"]
)
def test_check_fails_if_source_and_copy_differ(
    project: Path, name: str, capsys: pytest.CaptureFixture[str]
) -> None:
    with (project / name).open("a", encoding="utf-8") as file:
        file.write("More.\n")
    assert main(["--root", str(project), "check"]) == 1
    assert ".claude/skills/handoff/SKILL.md: out of date" in capsys.readouterr().out


def test_workflow_uses_the_installed_version(project: Path) -> None:
    record = json.loads((project / ".agents/installed.json").read_text(encoding="utf-8"))
    result, output = read_version(project)
    assert result.returncode == 0, result.stderr
    assert output == f"version={record['version']}\n"


def test_workflow_runs_the_check_of_that_release(project: Path) -> None:
    workflow = (project / WORKFLOW).read_text(encoding="utf-8")
    assert "      - id: installed\n        shell: python\n" in workflow
    assert workflow.endswith(
        """\
      - run: uvx --from "git+$TEMPLATE@refs/tags/v$VERSION" agentkit check
        env:
          TEMPLATE: https://github.com/BenBotsch/AgenticEngineeringTemplate
          VERSION: ${{ steps.installed.outputs.version }}
"""
    )


@pytest.mark.parametrize(
    "content",
    [
        None,
        "no json",
        "[]",
        "{}",
        '{"version": 1}',
        '{"version": "main"}',
        '{"version": "0.4.0\\n"}',
        '{"version": "0.4.0\\nother=1"}',
        '{"version": "0.4.0 --with x"}',
    ],
)
def test_workflow_stops_without_a_released_version(project: Path, content: str | None) -> None:
    record = project / ".agents/installed.json"
    record.unlink()
    if content is not None:
        record.write_text(content, encoding="utf-8")
    result, output = read_version(project)
    assert result.returncode == 1
    assert ".agents/installed.json" in result.stderr
    assert "Traceback" not in result.stderr
    assert output == ""


def test_workflow_has_the_pins_of_this_repository() -> None:
    """Dependabot does not update files under `templates/`, so this test asks for it."""
    shipped = (ROOT / "templates/sync-check.yml").read_text(encoding="utf-8")
    own = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    pins = PINS.findall(shipped)
    assert len(pins) == shipped.count("uses:") == 2
    assert set(pins) <= set(PINS.findall(own))
    uv = re.compile(r' version: "(.+)"')
    assert set(uv.findall(shipped)) == set(uv.findall(own))
