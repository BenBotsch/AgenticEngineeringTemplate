import json
import shutil
import tomllib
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


def run(template: Path, target: Path, names: str = "core", *options: str) -> int:
    return main(["--root", str(template), "install", str(target), "--modules", names, *options])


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
    project_file = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert data["version"] == project_file["project"]["version"]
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


def test_dry_run_reports_what_the_real_run_then_does(
    template: Path, project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    append(template / SKILL, "New step.\n")
    (template / ".agents/roles/scout.md").unlink()
    before = snapshot(project)
    capsys.readouterr()
    assert run(template, project, "core", "--dry-run") == 0
    planned = capsys.readouterr().out.splitlines()
    assert snapshot(project) == before
    assert run(template, project) == 0
    assert planned == ["Dry run, nothing was written.", *capsys.readouterr().out.splitlines()]
    assert "removed .agents/roles/scout.md" in planned
    assert "synced .claude/agents/scout.md" in planned


def test_dry_run_leaves_an_empty_project_empty(template: Path, tmp_path: Path) -> None:
    target = tmp_path / "empty"
    target.mkdir()
    assert run(template, target, "guard", "--dry-run") == 0
    assert list(target.iterdir()) == []


@pytest.mark.parametrize("given", [SKILL, SKILL.replace("/", "\\")])
def test_keep_settles_a_conflict_until_the_template_changes_again(
    template: Path, project: Path, given: str, capsys: pytest.CaptureFixture[str]
) -> None:
    append(template / SKILL, "New step.\n")
    content = append(project / SKILL, "Our step.\n")
    assert run(template, project) == 1
    assert "--keep" in capsys.readouterr().err
    assert run(template, project, "core", "--keep", given) == 0
    assert run(template, project) == 0
    assert (project / SKILL).read_text(encoding="utf-8") == content
    append(template / SKILL, "Another step.\n")
    assert run(template, project) == 1


def test_keep_rejects_a_file_it_does_not_manage(
    template: Path, project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    before = snapshot(project)
    assert run(template, project, "core", "--keep", "AGENTS.md") == 1
    assert "--keep" in capsys.readouterr().err
    assert snapshot(project) == before


def test_modules_are_optional_for_an_update(template: Path, project: Path) -> None:
    content = append(template / SKILL, "New step.\n")
    assert main(["--root", str(template), "install", str(project)]) == 0
    assert (project / SKILL).read_text(encoding="utf-8") == content


def test_modules_are_required_for_a_first_install(
    template: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["--root", str(template), "install", str(tmp_path)]) == 1
    assert "--modules" in capsys.readouterr().err


def test_missing_policy_entries_are_noted(
    template: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    target = tmp_path / "guarded"
    target.mkdir()
    assert run(template, target, "guard") == 0
    path = target / ".agents/policy.json"
    policy = json.loads(path.read_text(encoding="utf-8"))
    policy["protected_branches"] = ["trunk"]  # The project's choice, so no note.
    policy["human_owned_paths"].remove(".agents/checks/*")
    policy["secret_paths"] = "none"
    del policy["pull_request"]
    path.write_text(json.dumps(policy), encoding="utf-8")
    capsys.readouterr()
    assert run(template, target, "guard", "--dry-run") == 0
    out = capsys.readouterr().out
    assert "also lists \".agents/checks/*\" in 'human_owned_paths'" in out
    assert "also lists \"*.pem\" in 'secret_paths'" in out
    assert "has no 'pull_request'" in out
    assert "main" not in out


def test_policy_that_is_no_object_is_rejected(
    template: Path, project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (project / ".agents/policy.json").write_text("[]", encoding="utf-8")
    assert run(template, project, "guard") == 1
    assert "must be an object" in capsys.readouterr().err


def test_broken_own_role_writes_nothing(template: Path, project: Path) -> None:
    append(template / SKILL, "New step.\n")
    role = project / ".agents/roles/own.md"
    role.write_text("---\nname: own\ndescription: Use it\n---\n", encoding="utf-8")
    before = snapshot(project)
    assert run(template, project) == 1
    assert snapshot(project) == before


def test_conflict_in_an_own_skill_writes_nothing(
    template: Path, project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    append(template / SKILL, "New step.\n")
    for folder, text in ((".agents", "source"), (".claude", "other")):
        own = project / folder / "skills/own/SKILL.md"
        own.parent.mkdir(parents=True)
        own.write_text(text, encoding="utf-8")
    before = snapshot(project)
    assert run(template, project) == 1
    assert ".claude/skills/own/SKILL.md" in capsys.readouterr().err
    assert snapshot(project) == before
