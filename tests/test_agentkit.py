import json
import subprocess
import sys
import tomllib
from datetime import date
from pathlib import Path

import pytest

from agentkit.adapters import ConflictError, drift, sync, write
from agentkit.cli import main
from agentkit.frontmatter import parse
from agentkit.install import modules, resolve
from agentkit.landscape import stale
from agentkit.lint import lint

ROOT = Path(__file__).parents[1]


def run_install(target: Path, names: str) -> int:
    return main(["--root", str(ROOT), "install", str(target), "--modules", names])


def test_repository_is_consistent() -> None:
    assert lint(ROOT) == []
    assert drift(ROOT) == []


@pytest.mark.parametrize("name", list(modules(ROOT)))
def test_each_module_installs_alone(tmp_path: Path, name: str) -> None:
    assert run_install(tmp_path, name) == 0
    assert drift(tmp_path) == []
    assert lint(tmp_path) == ["AGENTS.md: replace the TODO entries"]
    assert run_install(tmp_path, name) == 0  # A second run changes nothing.


def test_modules_can_be_added_later(tmp_path: Path) -> None:
    assert run_install(tmp_path, "core,evidence") == 0
    (tmp_path / "AGENTS.md").write_text("# Own rules\n", encoding="utf-8")
    policy = tmp_path / ".agents/policy.json"
    text = policy.read_text(encoding="utf-8").replace('["gh", "pr", "create"]', '["make", "ship"]')
    policy.write_text(text, encoding="utf-8")
    assert run_install(tmp_path, "guard,roles") == 0
    assert (tmp_path / "AGENTS.md").read_text(encoding="utf-8") == "# Own rules\n"
    assert "Bash(make ship *)" in (tmp_path / ".claude/settings.json").read_text(encoding="utf-8")
    assert lint(tmp_path) == []
    assert (tmp_path / ".codex/hooks.json").exists()


@pytest.mark.parametrize("name", ["guard", "evidence"])
def test_scripts_pass_ruff_in_a_project_with_stricter_rules(tmp_path: Path, name: str) -> None:
    (tmp_path / "ruff.toml").write_text('lint.select = ["ALL"]\n', encoding="utf-8")
    assert run_install(tmp_path, name) == 0
    for command in (["check"], ["format", "--check"]):
        result = subprocess.run(
            [sys.executable, "-m", "ruff", *command, "--no-cache", "."],
            cwd=tmp_path,
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("name", [".agents/hooks/guard.py", ".claude/settings.json"])
def test_install_never_overwrites(tmp_path: Path, name: str) -> None:
    path = tmp_path / name
    path.parent.mkdir(parents=True)
    path.write_text("mine", encoding="utf-8")
    assert run_install(tmp_path, "guard") == 1
    assert [p for p in tmp_path.rglob("*") if p.is_file()] == [path]
    assert path.read_text(encoding="utf-8") == "mine"


def test_install_reports_bad_arguments(tmp_path: Path) -> None:
    assert run_install(tmp_path, "nope") == 1
    assert run_install(tmp_path / "missing", "core") == 1


def test_requirements_come_first() -> None:
    assert resolve(modules(ROOT), ["roles"]) == ["core", "review", "skills", "roles"]


def test_sync_repairs_and_removes_only_generated_files(tmp_path: Path) -> None:
    run_install(tmp_path, "roles")
    own = tmp_path / ".claude/skills/own/SKILL.md"
    own.parent.mkdir()
    own.write_text("own", encoding="utf-8")
    (tmp_path / ".claude/agents/scout.md").unlink()
    (tmp_path / ".agents/roles/reviewer.md").unlink()
    expected = [
        ".claude/agents/reviewer.md",
        ".claude/agents/scout.md",
        ".codex/agents/reviewer.toml",
    ]
    assert drift(tmp_path) == expected
    assert sync(tmp_path) == expected
    assert drift(tmp_path) == []
    assert not (tmp_path / ".codex/agents/reviewer.toml").exists()
    assert own.exists()


def test_sync_refuses_foreign_file(tmp_path: Path) -> None:
    (tmp_path / "AGENTS.md").write_text("# Rules\n", encoding="utf-8")
    (tmp_path / ".gemini").mkdir()
    (tmp_path / ".gemini/settings.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ConflictError):
        sync(tmp_path)


def test_lock_cannot_point_outside(tmp_path: Path) -> None:
    (tmp_path / ".agents").mkdir()
    (tmp_path / ".agents/generated.json").write_text('["../x"]', encoding="utf-8")
    with pytest.raises(ValueError, match="outside"):
        sync(tmp_path)


def test_roles_keep_their_limits() -> None:
    reviewer, _ = parse((ROOT / ".agents/roles/reviewer.md").read_text(encoding="utf-8"))
    claude = (ROOT / ".claude/agents/reviewer.md").read_text(encoding="utf-8")
    codex = tomllib.loads((ROOT / ".codex/agents/reviewer.toml").read_text(encoding="utf-8"))
    assert "\ntools: Read, Grep, Glob\n" in claude
    assert codex["description"] == reviewer["description"]
    assert set(codex) == {"name", "description", "developer_instructions"}


def test_claude_hook_blocks_when_it_fails() -> None:
    settings = json.loads((ROOT / ".claude/settings.json").read_text(encoding="utf-8"))
    assert settings["hooks"]["PreToolUse"][0]["hooks"][0]["onFailure"] == "block"


def test_lint_reports_problems(tmp_path: Path) -> None:
    (tmp_path / "AGENTS.md").write_text("x\n" * 81, encoding="utf-8")
    (tmp_path / "CLAUDE.md").write_text("own rules", encoding="utf-8")
    skill = tmp_path / ".agents/skills/Bad_Name/SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("---\nname: other\ndescription: Helps.\n---\n", encoding="utf-8")
    (tmp_path / ".agents/skills/empty").mkdir()
    assert len(lint(tmp_path)) == 5


@pytest.mark.parametrize(
    "text", ["no frontmatter", "---\nname: x", "---\na: b: c\n---\n", "---\na: [b]\n---\n"]
)
def test_frontmatter_rejects_what_it_cannot_read(text: str) -> None:
    with pytest.raises(ValueError):
        parse(text)


def test_old_entries_are_stale(tmp_path: Path) -> None:
    path = tmp_path / "tools.toml"
    path.write_text(
        'orchestration = []\n[[agents]]\nname = "X"\nchecked = 2026-01-01\n', encoding="utf-8"
    )
    assert stale(path, 90, date(2026, 4, 1)) == []
    assert stale(path, 90, date(2026, 4, 2)) == ["X was last checked on 2026-01-01"]


@pytest.mark.parametrize("content", ['{"a": 1}', "[1]", '"x"'])
def test_lock_must_be_a_list_of_paths(tmp_path: Path, content: str) -> None:
    (tmp_path / ".agents").mkdir()
    (tmp_path / ".agents/generated.json").write_text(content, encoding="utf-8")
    with pytest.raises(ValueError, match="paths to hashes"):
        drift(tmp_path)


def test_sync_reports_a_role_without_access(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    role = tmp_path / ".agents/roles/x.md"
    role.parent.mkdir(parents=True)
    role.write_text("---\nname: x\ndescription: Use it\n---\nbody\n", encoding="utf-8")
    assert main(["--root", str(tmp_path), "sync"]) == 1
    assert "access must be" in capsys.readouterr().err
    assert not (tmp_path / ".agents/generated.json").exists()


def test_missing_key_in_a_source_is_reported(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "AGENTS.md").write_text("# Rules\n", encoding="utf-8")
    (tmp_path / "data").mkdir()
    (tmp_path / "data/tools.toml").write_text("[aspects]\n", encoding="utf-8")
    assert main(["--root", str(tmp_path), "sync"]) == 1
    assert "missing key" in capsys.readouterr().err


def test_write_replaces_a_file_without_leftovers(tmp_path: Path) -> None:
    target = tmp_path / "a/b.txt"
    write(target, "one\n")
    write(target, "two\n")
    assert target.read_text(encoding="utf-8") == "two\n"
    assert [p.name for p in target.parent.iterdir()] == ["b.txt"]


def test_check_reports_lint_problems_and_drift(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run_install(tmp_path, "roles")
    assert main(["--root", str(tmp_path), "check"]) == 1  # The TODO entries are still there.
    assert "replace the TODO entries" in capsys.readouterr().out
    (tmp_path / "AGENTS.md").write_text("# Own rules\n", encoding="utf-8")
    assert main(["--root", str(tmp_path), "check"]) == 0
    (tmp_path / ".claude/agents/scout.md").write_text("edited", encoding="utf-8")
    assert main(["--root", str(tmp_path), "check"]) == 1
    assert "scout.md: out of date" in capsys.readouterr().out


def test_check_fails_on_old_tool_entries(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["--root", str(ROOT), "check", "--max-age-days", "0"]) == 1
    assert "was last checked on" in capsys.readouterr().out


def test_modules_and_sync_commands(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--root", str(ROOT), "modules"]) == 0
    assert "guard" in capsys.readouterr().out
    run_install(tmp_path, "skills")
    assert main(["--root", str(tmp_path), "sync"]) == 0
    assert "Nothing to do." in capsys.readouterr().out.splitlines()[-1]


def test_lint_reports_each_remaining_problem(tmp_path: Path) -> None:
    (tmp_path / "AGENTS.md").write_text("# Rules\nTODO\n", encoding="utf-8")
    broken = tmp_path / ".agents/skills/broken/SKILL.md"
    broken.parent.mkdir(parents=True)
    broken.write_text("no frontmatter", encoding="utf-8")
    long = tmp_path / ".agents/skills/long/SKILL.md"
    long.parent.mkdir(parents=True)
    long.write_text("---\nname: long\ndescription: \n---\n" + "x\n" * 200, encoding="utf-8")
    role = tmp_path / ".agents/roles/odd.md"
    role.parent.mkdir(parents=True)
    role.write_text("---\nname: odd\ndescription: Use it\naccess: root\n---\n", encoding="utf-8")
    problems = "\n".join(lint(tmp_path))
    assert "replace the TODO entries" in problems
    assert "frontmatter is missing" in problems
    assert "description must have 1 to 1024 characters" in problems
    assert "more than 200 lines" in problems
    assert "access must be 'read-only' or 'write'" in problems
    assert "AGENTS.md: file is missing" in "\n".join(lint(tmp_path / "empty"))


SCOUT = ".claude/agents/scout.md"


@pytest.mark.parametrize("command", ["sync", "install"])
def test_hand_edit_in_a_generated_file_is_kept(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], command: str
) -> None:
    run_install(tmp_path, "roles")
    (tmp_path / SCOUT).write_text("edited", encoding="utf-8")
    (tmp_path / ".agents/roles/reviewer.md").unlink()  # A change that must not happen halfway.
    lock = (tmp_path / ".agents/generated.json").read_text(encoding="utf-8")
    if command == "sync":
        assert main(["--root", str(tmp_path), "sync"]) == 1
    else:
        assert run_install(tmp_path, "roles") == 1
    error = capsys.readouterr().err
    assert SCOUT in error
    assert "into its source" in error
    assert (tmp_path / SCOUT).read_text(encoding="utf-8") == "edited"
    assert (tmp_path / ".agents/generated.json").read_text(encoding="utf-8") == lock


def test_sync_keeps_an_edited_file_that_it_would_delete(tmp_path: Path) -> None:
    run_install(tmp_path, "roles")
    (tmp_path / SCOUT).write_text("edited", encoding="utf-8")
    (tmp_path / ".agents/roles/scout.md").unlink()
    with pytest.raises(ConflictError, match="scout"):
        sync(tmp_path)
    assert (tmp_path / SCOUT).exists()


def test_sync_updates_an_unedited_file_after_a_source_change(tmp_path: Path) -> None:
    run_install(tmp_path, "roles")
    source = tmp_path / ".agents/roles/scout.md"
    source.write_text(source.read_text(encoding="utf-8") + "More.\n", encoding="utf-8")
    assert SCOUT in sync(tmp_path)
    assert "More." in (tmp_path / SCOUT).read_text(encoding="utf-8")


def test_a_list_lock_is_replaced_by_hashes(tmp_path: Path) -> None:
    run_install(tmp_path, "roles")
    path = tmp_path / ".agents/generated.json"
    hashes = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps(list(hashes)), encoding="utf-8")
    (tmp_path / SCOUT).write_text("edited", encoding="utf-8")
    assert sync(tmp_path) == [SCOUT]  # Without a hash, an edit cannot be recognized.
    assert json.loads(path.read_text(encoding="utf-8")) == hashes


def test_drift_reports_a_wrong_hash(tmp_path: Path) -> None:
    run_install(tmp_path, "roles")
    path = tmp_path / ".agents/generated.json"
    hashes = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps(hashes | {SCOUT: "0"}), encoding="utf-8")
    assert drift(tmp_path) == [SCOUT]


def test_a_module_conflict_has_no_hint_about_generated_files(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run_install(tmp_path, "guard")
    (tmp_path / ".agents/installed.json").unlink()
    (tmp_path / ".agents/hooks/guard.py").write_text("old", encoding="utf-8")
    assert run_install(tmp_path, "guard") == 1
    error = capsys.readouterr().err
    assert "--keep" in error
    assert "into its source" not in error


def test_interrupted_write_leaves_the_old_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "file.txt"
    write(target, "old\n")

    def interrupt(source: Path, destination: Path) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr("agentkit.adapters.os.replace", interrupt)
    with pytest.raises(KeyboardInterrupt):
        write(target, "new\n")
    assert target.read_text(encoding="utf-8") == "old\n"
    assert [p.name for p in tmp_path.iterdir()] == ["file.txt"]
