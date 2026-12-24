"""PreToolUse hook shared by Claude Code and Codex.

Reads the hook event from stdin and denies tool calls that break `.agents/policy.json`. It catches
mistakes and is no security boundary: a script can do what this hook would deny as a command.
Sandboxing and server-side branch rules have to cover that.
"""

from __future__ import annotations

import fnmatch
import json
import re
import shlex
import subprocess
import sys
from pathlib import Path, PurePosixPath
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
SHELLS = {"bash", "sh", "zsh", "dash", "powershell", "pwsh"}
KEYWORDS = {"!", "{", "if", "then", "elif", "else", "while", "until", "do"}
WRAPPERS = {"sudo", "env", "command", "nohup", "time", "exec", "nice", "timeout", "xargs"}
CHECKED = {"git", "gh", "cmd"} | SHELLS
PRINTERS = {"echo", "printf"}  # Their arguments are text, not commands.
WHOLE_TREE = {".", ":/"}
GIT_OPTIONS_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace"}
PUSH_OPTIONS_WITH_VALUE = {"-o", "--push-option", "--repo", "--receive-pack", "--exec"}
NO_VERIFY = re.compile(r"-[aepqsvz]*n")  # Also in a group such as -anm.
PATCH_PATH = re.compile(r"^\*\*\* (?:(?:Add|Update|Delete) File|Move to): (.+)$", re.MULTILINE)


def program(word: str) -> str:
    """Return the lower-case program name without directory and `.exe`."""
    return re.split(r"[\\/]", word)[-1].lower().removesuffix(".exe")


def split_commands(text: str) -> list[list[str]]:
    """Split a shell line into simple commands at `;`, `&`, `|`, parentheses and line breaks."""
    text = re.sub(r"\\\r?\n", " ", text)
    lexer = shlex.shlex(re.sub(r"\r?\n", " ; ", text), posix=True, punctuation_chars=";&|()")
    lexer.whitespace_split = True
    lexer.commenters = ""
    try:
        words = list(lexer)
    except ValueError:  # Unbalanced quotes, for example in a heredoc.
        return [part.split() for part in re.split(r"[;&|()\n]+", text) if part.strip()]
    commands: list[list[str]] = [[]]
    for word in words:
        if word and set(word) <= set(";&|()"):
            commands.append([])
        else:
            commands[-1].append(word)
    return [command for command in commands if command]


def short_flag(args: list[str], letter: str) -> bool:
    return any(re.fullmatch(r"-[A-Za-z]+", arg) and letter in arg for arg in args)


def arguments(args: list[str]) -> list[str]:
    """Drop redirections and a trailing comment."""
    kept: list[str] = []
    skip = False
    for arg in args:
        if arg.startswith("#"):
            break
        redirect = re.match(r"\d*[<>]+", arg)
        if not skip and not redirect:
            kept.append(arg)
        skip = redirect is not None and redirect[0] == arg  # The file name is the next word.
    return kept


def current_branch(cwd: Path | None) -> str | None:
    """Return the checked out branch, or None if there is none to tell."""
    if cwd is None:
        return None
    command = ["git", "-C", str(cwd), "symbolic-ref", "--quiet", "HEAD"]
    result = subprocess.run(command, capture_output=True, text=True, check=False, timeout=10)
    return result.stdout.strip().removeprefix("refs/heads/") or None


def check_push(args: list[str], protected: list[str], cwd: Path | None) -> str | None:
    args = arguments(args)
    if short_flag(args, "f") or any(arg.startswith(("--force", "--mirror")) for arg in args):
        return "Force pushes rewrite shared history. Push a new commit instead."
    if {"--all", "--branches"} & set(args):
        return "This pushes protected branches as well. Name the work branch."
    positional: list[str] = []
    skip = False
    for arg in args:
        if skip:
            skip = False
        elif arg in PUSH_OPTIONS_WITH_VALUE:
            skip = True
        elif not arg.startswith("-"):
            positional.append(arg)
    refspecs = positional[1:]
    if not refspecs and not {"--tags", "--delete", "-d"} & set(args):
        refspecs = ["HEAD"]  # A push without a refspec takes the current branch.
    for refspec in refspecs:
        if refspec.startswith("+"):
            return "A refspec with + is a force push. Push a new commit instead."
        target = refspec.split(":")[-1].removeprefix("refs/heads/")
        if target in {"HEAD", "@"}:
            target = current_branch(cwd) or target
        if target in protected:
            return f"'{target}' is protected. Push a work branch and open a pull request."
    return None


def discards_tree(command: str, args: list[str]) -> bool:
    """Return whether the command throws away every uncommitted change."""
    if command not in {"checkout", "restore"} or not WHOLE_TREE & set(args):
        return False
    staged = "--staged" in args or short_flag(args, "S")
    worktree = "--worktree" in args or short_flag(args, "W")
    # Restoring only the index leaves the files as they are.
    return command == "checkout" or worktree or not staged


def check_git(
    args: list[str],
    policy: dict[str, Any],
    cwd: Path | None,
    depth: int,
    inherited: dict[str, str] | None = None,
) -> str | None:
    aliases = dict(inherited or {})
    while args and args[0].startswith("-"):
        value = args[1] if len(args) > 1 else ""
        if args[0] == "-c":
            key, _, setting = value.partition("=")
            if key.lower() == "core.hookspath":
                return "Changing core.hooksPath bypasses the git hooks."
            if key.lower().startswith("alias."):
                aliases[key[len("alias.") :].lower()] = setting
        elif args[0] == "-C" and cwd is not None:
            cwd /= value
        args = args[2 if args[0] in GIT_OPTIONS_WITH_VALUE else 1 :]
    if not args:
        return None
    command, rest = args[0], args[1:]
    if (alias := aliases.get(command.lower())) is not None and depth < 3:
        if alias.startswith("!"):
            line = " ".join([alias[1:], *map(shlex.quote, rest)])
            reason = check_command(line, policy, cwd, depth + 1, aliases)
        else:
            words = [*shlex.split(alias), *rest]
            reason = check_git(words, policy, cwd, depth + 1, aliases)
        if reason:  # Git ignores an alias named like a built-in, so check the command too.
            return reason
    if discards_tree(command, rest):  # Before the paths after "--" are cut off.
        return "This discards all uncommitted changes. Use git stash or ask a human."
    if "--" in rest:
        rest = rest[: rest.index("--")]
    if "--no-verify" in rest or (command == "commit" and any(map(NO_VERIFY.match, rest))):
        return "Do not skip git hooks. Fix what the hook reports."
    if "--no-gpg-sign" in rest:
        return "Do not skip commit signing."
    if command == "push":
        return check_push(rest, policy["protected_branches"], cwd)
    if command == "reset" and "--hard" in rest:
        return "git reset --hard discards work. Use git stash or ask a human."
    if command == "clean" and (short_flag(rest, "f") or "--force" in rest):
        return "git clean -f deletes untracked files. Use git clean -n and ask a human."
    if command == "stash" and rest[:1] == ["clear"]:
        return "git stash clear deletes every stash. Ask a human."
    if command == "branch" and (short_flag(rest, "D") or {"--delete", "--force"} <= set(rest)):
        return "git branch -D can delete unmerged work. Use git branch -d."
    return None


def unwrap(words: list[str]) -> list[str]:
    """Drop shell keywords, assignments and wrapper programs in front of a command."""
    while words:
        if words[0] in KEYWORDS or re.match(r"^\w+=", words[0]):
            words = words[1:]
        elif program(words[0]) in WRAPPERS:
            # A wrapper has options and values of its own, so jump to the first checked program.
            found = CHECKED | PRINTERS
            starts = (i for i in range(1, len(words)) if program(words[i]) in found)
            words = words[next(starts, len(words)) :]
        else:
            break
    return words


def check_command(
    text: str,
    policy: dict[str, Any],
    cwd: Path | None,
    depth: int = 0,
    aliases: dict[str, str] | None = None,
) -> str | None:
    """Return the reason to deny a shell command, or None."""
    for words in map(unwrap, split_commands(text)):
        if not words:
            continue
        name, args = program(words[0]), words[1:]
        reason = None
        if name == "git":
            reason = check_git(args, policy, cwd, depth, aliases)
        if name == "cd" or (name == "git" and {"switch", "checkout"} & set(args)):
            cwd = None  # The branch for the rest of the line cannot be told in advance.
        elif name == "gh" and args[:2] == ["pr", "merge"]:
            reason = "A human merges pull requests."
        elif (name in SHELLS or name == "cmd") and depth < 3:
            # Git Bash needs "//c" to pass "/c" on to cmd.
            flag = r"//?[ck]" if name == "cmd" else r"-[a-z]*c|-command"
            for index, arg in enumerate(args[:-1]):
                if re.fullmatch(flag, arg.lower()):
                    line = " ".join(args[index + 1 :])
                    reason = check_command(line, policy, cwd, depth + 1)
                    break
        if reason:
            return reason
    return None


def check_path(raw: str, policy: dict[str, Any], generated: list[str], cwd: Path) -> str | None:
    """Return the reason to deny an edit of a file, or None."""
    path = (cwd / raw).resolve()
    name = path.name.lower()

    def matches(value: str, patterns: list[str]) -> bool:
        return any(fnmatch.fnmatchcase(value, pattern.lower()) for pattern in patterns)

    if matches(name, policy["secret_paths"]) and not matches(name, policy["secret_exceptions"]):
        return f"{path.name} may hold secrets. A human edits it."
    if not path.is_relative_to(ROOT):
        return None
    relative = str(PurePosixPath(path.relative_to(ROOT))).lower()
    if matches(relative, policy["human_owned_paths"]):
        return f"{relative} controls the agents. Propose the change to a human."
    if relative in {item.lower() for item in generated}:
        return f"{relative} is generated. Edit its source and run 'agentkit sync'."
    return None


def evaluate(event: dict[str, Any]) -> str | None:
    """Return the reason to deny the tool call described by a hook event, or None."""
    policy = json.loads((ROOT / ".agents/policy.json").read_text(encoding="utf-8"))
    lock = ROOT / ".agents/generated.json"
    generated = json.loads(lock.read_text(encoding="utf-8")) if lock.exists() else []
    tool, data = event["tool_name"], event["tool_input"]
    cwd = Path(event.get("cwd") or ROOT)
    if tool in {"Bash", "PowerShell"}:
        return check_command(data["command"], policy, cwd)
    if tool == "apply_patch":
        paths = [match.strip() for match in PATCH_PATH.findall(data["command"])]
    else:
        paths = [data[key] for key in ("file_path", "notebook_path") if key in data]
    return next((r for p in paths if (r := check_path(p, policy, generated, cwd))), None)


def main() -> int:
    try:
        # PowerShell may put a byte order mark in front of piped text.
        reason = evaluate(json.loads(sys.stdin.buffer.read().decode("utf-8-sig")))
    except Exception as error:  # A broken guard must block, and only exit code 2 does.
        print(f"guard.py failed: {type(error).__name__}: {error}", file=sys.stderr)
        return 2
    if reason:
        output = {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
        print(json.dumps({"hookSpecificOutput": output}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
