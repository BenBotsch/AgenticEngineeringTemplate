import json
from pathlib import Path
from typing import Any

import pytest

from agentkit.adapters import drift, sync
from agentkit.cli import main

ROOT = Path(__file__).parents[1]
SETTINGS = ".claude/settings.json"
SOURCE = ".agents/claude-settings.json"
OWN_HOOK = {"matcher": "Bash", "hooks": [{"type": "command", "command": "our-check"}]}
OWN = {
    "model": "opus",
    "permissions": {"allow": ["Bash(make *)"], "deny": ["Read(**/.env)", "Read(**/secrets/**)"]},
    "hooks": {"PreToolUse": [OWN_HOOK], "Stop": [{"hooks": [{"type": "command", "command": "x"}]}]},
}


def run(target: Path, *options: str, modules: str = "guard") -> int:
    return main(["--root", str(ROOT), "install", str(target), "--modules", modules, *options])


def put(target: Path, name: str, content: object, encoding: str = "utf-8") -> str:
    path = target / name
    path.parent.mkdir(parents=True, exist_ok=True)
    text = content if isinstance(content, str) else json.dumps(content, indent=4)
    path.write_text(text, encoding=encoding)
    return text


def read(target: Path, name: str) -> dict[str, Any]:
    result: dict[str, Any] = json.loads((target / name).read_text(encoding="utf-8"))
    return result


def files(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def guard_handlers(settings: dict[str, Any]) -> list[dict[str, Any]]:
    handlers = [h for group in settings["hooks"]["PreToolUse"] for h in group["hooks"]]
    return [h for h in handlers if "guard.py" in json.dumps(h)]


def assert_merged(target: Path) -> None:
    settings = read(target, SETTINGS)
    assert settings["model"] == "opus"
    assert settings["permissions"]["allow"] == ["Bash(make *)"]
    assert settings["permissions"]["deny"].count("Read(**/.env)") == 1
    assert "Read(**/secrets/**)" in settings["permissions"]["deny"]
    assert "Read(**/*.pem)" in settings["permissions"]["deny"]
    assert "Bash(git push *)" in settings["permissions"]["ask"]
    assert settings["hooks"]["PreToolUse"][0] == OWN_HOOK
    assert len(guard_handlers(settings)) == 1
    assert "Stop" in settings["hooks"]


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig"])
def test_existing_settings_move_to_their_source(
    tmp_path: Path, encoding: str, capsys: pytest.CaptureFixture[str]
) -> None:
    put(tmp_path, SETTINGS, OWN, encoding)
    assert run(tmp_path) == 0
    assert f"moved {SETTINGS} to {SOURCE}" in capsys.readouterr().out
    assert read(tmp_path, SOURCE) == OWN
    assert_merged(tmp_path)
    assert drift(tmp_path) == []
    before = files(tmp_path)
    assert run(tmp_path) == 0
    assert files(tmp_path) == before


def test_dry_run_of_the_move(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    put(tmp_path, SETTINGS, OWN)
    before = files(tmp_path)
    assert run(tmp_path, "--dry-run") == 0
    planned = capsys.readouterr().out.splitlines()
    assert files(tmp_path) == before
    assert run(tmp_path) == 0
    assert planned == ["Dry run, nothing was written.", *capsys.readouterr().out.splitlines()]


def test_interrupted_move_can_be_repeated(tmp_path: Path) -> None:
    text = put(tmp_path, SETTINGS, OWN)
    put(tmp_path, SOURCE, text)
    assert run(tmp_path) == 0
    assert_merged(tmp_path)


def test_two_different_sources_are_a_conflict(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    put(tmp_path, SETTINGS, OWN)
    put(tmp_path, SOURCE, {"model": "sonnet"})
    before = files(tmp_path)
    assert run(tmp_path) == 1
    assert SETTINGS in capsys.readouterr().err
    assert files(tmp_path) == before


def test_settings_stay_without_the_guard(tmp_path: Path) -> None:
    text = put(tmp_path, SETTINGS, OWN)
    assert run(tmp_path, modules="core") == 0
    assert (tmp_path / SETTINGS).read_text(encoding="utf-8") == text
    assert not (tmp_path / SOURCE).exists()


def test_sync_adds_settings_written_later(tmp_path: Path) -> None:
    assert run(tmp_path) == 0
    put(tmp_path, SOURCE, OWN)
    assert drift(tmp_path) == [SETTINGS]
    assert sync(tmp_path) == [SETTINGS]
    assert_merged(tmp_path)


def test_hand_merged_guard_hook_is_replaced(tmp_path: Path) -> None:
    weak = {"type": "command", "command": "python .agents\\hooks\\guard.py"}
    keep = {"type": "command", "command": "our-check"}
    put(tmp_path, SETTINGS, {"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [weak, keep]}]}})
    assert run(tmp_path) == 0
    settings = read(tmp_path, SETTINGS)
    assert [h["onFailure"] for h in guard_handlers(settings)] == ["block"]
    assert settings["hooks"]["PreToolUse"][0] == {"matcher": "Bash", "hooks": [keep]}


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ("{", "not valid JSON"),
        ("[]", "unexpected structure"),
        ('{"permissions": []}', "unexpected structure"),
        ('{"permissions": {"deny": "x"}}', "unexpected structure"),
        ('{"hooks": {"PreToolUse": {}}}', "unexpected structure"),
        ('{"hooks": {"PreToolUse": [{"hooks": "x"}]}}', "unexpected structure"),
        ('{"disableAllHooks": true}', "disableAllHooks"),
    ],
)
def test_unusable_settings_write_nothing(
    tmp_path: Path, content: str, message: str, capsys: pytest.CaptureFixture[str]
) -> None:
    put(tmp_path, SETTINGS, content)
    before = files(tmp_path)
    assert run(tmp_path) == 1
    assert message in capsys.readouterr().err
    assert files(tmp_path) == before
