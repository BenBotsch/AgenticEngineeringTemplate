import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from agentkit.adapters import drift
from agentkit.cli import main

ROOT = Path(__file__).parents[1]
SKILL = ".agents/skills/handoff/SKILL.md"


@pytest.fixture
def template(tmp_path: Path) -> Path:
    """A copy of this template that a test can change to act as a newer version."""
    source = tmp_path / "template"
    for name in (".agents", ".github", "templates"):
        shutil.copytree(ROOT / name, source / name, ignore=shutil.ignore_patterns("__pycache__"))
    for name in ("agentkit.toml", "pyproject.toml", "REVIEW.md"):
        shutil.copy(ROOT / name, source / name)
    return source


@pytest.fixture
def project(tmp_path: Path, template: Path) -> Path:
    target = tmp_path / "project"
    target.mkdir()
    assert run(template, target, "roles") == 0
    return target


def run(template: Path, target: Path, names: str = "core") -> int:
    return main(["--root", str(template), "install", str(target), "--modules", names])


def append(path: Path, text: str) -> str:
    content = path.read_text(encoding="utf-8") + text
    path.write_text(content, encoding="utf-8")
    return content


def snapshot(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def record(project: Path) -> dict[str, Any]:
    result: dict[str, Any] = json.loads(
        (project / ".agents/installed.json").read_text(encoding="utf-8")
    )
    return result


def test_install_records_the_module_files(project: Path) -> None:
    data = record(project)
    assert data["version"] == "0.1.0"
    assert data["modules"] == ["core", "review", "skills", "roles"]
    assert SKILL in data["files"]
    assert "AGENTS.md" not in data["files"]  # Belongs to the project.


def test_untouched_file_follows_the_template(template: Path, project: Path) -> None:
    content = append(template / SKILL, "New step.\n")
    assert run(template, project) == 0
    assert (project / SKILL).read_text(encoding="utf-8") == content
    assert drift(project) == []


def test_own_change_stays_while_the_template_is_unchanged(
    template: Path, project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    content = append(project / SKILL, "Our step.\n")
    for _ in range(2):
        assert run(template, project) == 0
        assert f"kept {SKILL}" in capsys.readouterr().out
    assert (project / SKILL).read_text(encoding="utf-8") == content
    assert drift(project) == []  # The adapters follow the project's version.


def test_change_on_both_sides_writes_nothing(
    template: Path, project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    append(template / SKILL, "New step.\n")
    append(template / ".agents/roles/scout.md", "New rule.\n")
    append(project / SKILL, "Our step.\n")
    before = snapshot(project)
    assert run(template, project) == 1
    assert SKILL in capsys.readouterr().err
    assert snapshot(project) == before


def test_deleted_file_is_restored(
    template: Path, project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (project / SKILL).unlink()
    assert run(template, project) == 0
    assert f"restored {SKILL}" in capsys.readouterr().out
    assert (project / SKILL).exists()


def test_file_removed_from_the_template_is_deleted(template: Path, project: Path) -> None:
    (template / ".agents/roles/scout.md").unlink()
    assert run(template, project) == 0
    for name in (".agents/roles/scout.md", ".claude/agents/scout.md", ".codex/agents/scout.toml"):
        assert not (project / name).exists()
    assert ".agents/roles/scout.md" not in record(project)["files"]
    assert drift(project) == []


@pytest.mark.parametrize("gone", [False, True])
def test_removal_keeps_own_work(
    template: Path, project: Path, gone: bool, capsys: pytest.CaptureFixture[str]
) -> None:
    role = project / ".agents/roles/scout.md"
    if gone:
        role.unlink()
    else:
        append(role, "Our rule.\n")
    (template / ".agents/roles/scout.md").unlink()
    assert run(template, project) == 0
    assert role.exists() is not gone
    assert ("kept .agents/roles/scout.md" in capsys.readouterr().out) is not gone
    assert ".agents/roles/scout.md" not in record(project)["files"]


def test_module_removed_from_the_template_drops_out(template: Path, project: Path) -> None:
    manifest = template / "agentkit.toml"
    text = manifest.read_text(encoding="utf-8")
    manifest.write_text(text.replace("[modules.roles]", "[modules.other]"), encoding="utf-8")
    assert run(template, project) == 0
    assert record(project)["modules"] == ["core", "review", "skills"]
    assert not (project / ".agents/roles/scout.md").exists()


def test_file_handed_to_the_project_is_not_deleted(template: Path, project: Path) -> None:
    manifest = template / "agentkit.toml"
    text = manifest.read_text(encoding="utf-8")
    manifest.write_text(
        text.replace("project_owned = [", f'project_owned = ["{SKILL}", '), encoding="utf-8"
    )
    assert run(template, project) == 0
    assert (project / SKILL).exists()
    assert SKILL not in record(project)["files"]


def test_windows_line_endings_are_no_change(
    template: Path, project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = project / SKILL
    path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
    capsys.readouterr()
    assert run(template, project) == 0
    assert capsys.readouterr().out == "Nothing to do.\n"
    content = append(template / SKILL, "New step.\n")
    assert run(template, project) == 0
    assert path.read_text(encoding="utf-8") == content


def test_project_without_record_adopts_identical_files(template: Path, project: Path) -> None:
    (project / ".agents/installed.json").unlink()
    assert run(template, project, "roles") == 0
    assert SKILL in record(project)["files"]


@pytest.mark.parametrize(
    "content",
    ["[]", '{"modules": [1], "files": {}}', '{"modules": [], "files": {"a": 1}}'],
)
def test_broken_record_is_rejected(
    template: Path, project: Path, content: str, capsys: pytest.CaptureFixture[str]
) -> None:
    (project / ".agents/installed.json").write_text(content, encoding="utf-8")
    assert run(template, project) == 1
    assert "unexpected format" in capsys.readouterr().err


def test_record_cannot_delete_outside_the_project(template: Path, project: Path) -> None:
    outside = project.parent / "outside.txt"
    outside.write_text("x", encoding="utf-8")
    (project / ".agents/installed.json").write_text(
        '{"modules": [], "files": {"../outside.txt": "0"}}', encoding="utf-8"
    )
    assert run(template, project) == 1
    assert outside.exists()
