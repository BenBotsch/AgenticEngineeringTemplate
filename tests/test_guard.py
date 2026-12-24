import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from agentkit.adapters import CODEX_GUARD

ROOT = Path(__file__).parents[1]
SCRIPT = ROOT / ".agents/hooks/guard.py"


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("guard", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


guard = load()


def shell(command: str) -> Any:
    return guard.evaluate({"tool_name": "Bash", "tool_input": {"command": command}})


@pytest.mark.parametrize(
    "command",
    [
        "git push --force origin topic",
        "git push -uf origin topic",
        "git push --force-with-lease",
        "git push origin +topic",
        "git push origin main",
        "git push origin HEAD:refs/heads/main",
        "git push -o ci.skip origin main",
        "git reset --hard HEAD~1",
        "git clean -fdx",
        "git branch -D topic",
        "git commit -n -m x",
        "git commit -anm x",
        "git push --all origin",
        "git commit -m x --no-verify",
        "git -C sub -c core.hooksPath=/dev/null commit -m x",
        "cd x && git reset --hard",
        "cd x&&git reset --hard",
        "echo a\ngit reset --hard",
        "git \\\n reset --hard",
        "FOO=1 sudo git reset --hard",
        'bash -lc "git reset --hard"',
        'powershell -NoProfile -Command "git reset --hard"',
        '"C:/Program Files/Git/bin/git.exe" reset --hard',
        "gh pr merge 3 --squash",
        "if true; then git reset --hard; fi",
        "for r in a b; do git push -f; done",
        "while git reset --hard; do :; done",
        "{ git reset --hard; }",
        "cmd /c git push --force",
        'cmd //c "git reset --hard"',
        "timeout 5 git reset --hard",
        "env -i git reset --hard",
        "sudo -u dev git push origin main",
        "echo x | xargs -n 1 git reset --hard",
        'timeout 5 bash -c "git reset --hard"',
        "git checkout .",
        "git checkout -- .",
        "git restore .",
        "git restore --staged --worktree :/",
        "git stash clear",
        "git -c alias.x='reset --hard' x",
        "git -c alias.x=push x --force",
        "git -c alias.x='!git reset --hard' x",
        "git -c alias.a=b -c alias.b='clean -f' a",
        "git -c alias.push=status push --force",
        "git -c alias.a='!git b' -c alias.b='reset --hard' a",
    ],
)
def test_denies_command(command: str) -> None:
    assert shell(command)


@pytest.mark.parametrize(
    "command",
    [
        "git push -u origin topic",
        "git push origin develop",
        "git push origin main-menu",
        "git status",
        "git clean -n",
        "git reset --soft HEAD~1",
        "git branch -d topic",
        "git commit -m 'explain git reset --hard'",
        "git log -n 3",
        "git commit -mnew",
        "git checkout -- --no-verify",
        "echo it's fine",
        "gh pr view 3",
        "",
        "if true; then git status; fi",
        "cmd /c git status",
        "timeout 5 git log",
        "sudo apt install git",
        "command -v git",
        "echo then git reset --hard",
        "git checkout topic",
        "git checkout -- src/app.py",
        "git restore src/app.py",
        "git restore --staged .",
        "git stash pop",
        "git -c alias.x=status x",
        "git -c alias.x=x x",
        "timeout 5 echo git reset --hard",
    ],
)
def test_allows_command(command: str) -> None:
    assert shell(command) is None


@pytest.mark.parametrize(
    ("path", "denied"),
    [
        (".env", True),
        ("sub/.env.production", True),
        (".env.example", False),
        (".agents/policy.json", True),
        (".agents/hooks/guard.py", True),
        (".claude/settings.local.json", True),
        (".agents/installed.json", True),
        (".agents/generated.json", True),
        (".agents/claude-settings.json", True),
        ("docs/../.agents/policy.json", True),
        (".claude/skills/handoff/SKILL.md", True),
        (".agents/skills/handoff/SKILL.md", False),
        ("README.md", False),
    ],
)
def test_protects_files_in_both_tools(path: str, denied: bool) -> None:
    claude = {"tool_name": "Write", "tool_input": {"file_path": str(ROOT / path)}}
    patch = f"*** Begin Patch\n*** Update File: {path}\n@@\n-a\n+b\n*** End Patch"
    codex = {"tool_name": "apply_patch", "tool_input": {"command": patch}, "cwd": str(ROOT)}
    assert bool(guard.evaluate(claude)) is denied
    assert bool(guard.evaluate(codex)) is denied


def test_checks_move_target() -> None:
    patch = "*** Begin Patch\n*** Update File: a.txt\n*** Move to: .env\n*** End Patch"
    event = {"tool_name": "apply_patch", "tool_input": {"command": patch}, "cwd": str(ROOT)}
    assert guard.evaluate(event)


def test_broken_input_blocks() -> None:
    result = subprocess.run([sys.executable, SCRIPT], input=b"{", capture_output=True, check=False)
    assert result.returncode == 2
    assert b"guard.py failed" in result.stderr


def test_accepts_byte_order_mark() -> None:
    event = b'\xef\xbb\xbf{"tool_name": "Bash", "tool_input": {"command": "git status"}}'
    result = subprocess.run([sys.executable, SCRIPT], input=event, capture_output=True, check=False)
    assert (result.returncode, result.stdout) == (0, b"")


def test_codex_command_works_from_subdirectory(tmp_path: Path) -> None:
    """Runs the generated command through the shell of the platform."""
    (tmp_path / "sub").mkdir()
    shutil.copytree(ROOT / ".agents", tmp_path / ".agents")
    subprocess.run(["git", "init", "-q", tmp_path], check=True)
    event = {"tool_name": "Bash", "tool_input": {"command": "git reset --hard"}}
    result = subprocess.run(
        CODEX_GUARD,
        shell=True,
        cwd=tmp_path / "sub",
        input=json.dumps(event),
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(result.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"


@pytest.mark.parametrize(
    ("branch", "command", "denied"),
    [
        ("main", "git push origin HEAD", True),
        ("main", "git push origin @", True),
        ("main", "git push", True),
        ("main", "git push origin 2>&1", True),
        ("main", "git push > push.log", True),
        ("main", "git push origin # publish", True),
        ("main", "git push -u origin", True),
        ("main", "git push origin --tags", False),
        ("main", "git push origin HEAD:topic", False),
        ("topic", "git push origin HEAD", False),
        ("topic", "git push", False),
    ],
)
def test_push_of_the_current_branch(
    tmp_path: Path, branch: str, command: str, denied: bool
) -> None:
    subprocess.run(["git", "init", "-q", "-b", branch, tmp_path / "repo"], check=True)
    for cwd, line in ((tmp_path / "repo", command), (tmp_path, f"git -C repo {command[4:]}")):
        event = {"tool_name": "Bash", "tool_input": {"command": line}, "cwd": str(cwd)}
        assert bool(guard.evaluate(event)) is denied


def test_push_after_a_branch_switch_is_not_guessed(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q", "-b", "main", tmp_path], check=True)
    command = "git switch -c topic && git push -u origin HEAD"
    event = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(tmp_path)}
    assert guard.evaluate(event) is None


def test_tag_named_like_the_branch_does_not_hide_it(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q", "-b", "main", tmp_path], check=True)
    git = ["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@example.com"]
    subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "x"], check=True)
    subprocess.run([*git, "tag", "main"], check=True)
    event = {"tool_name": "Bash", "tool_input": {"command": "git push"}, "cwd": str(tmp_path)}
    assert guard.evaluate(event)
