# Security

An agent that reads untrusted text, has access to secrets and can send data out can be made to leak
them. Remove at least one of the three.

## Layers

| Layer | Protects against | Set up by |
|---|---|---|
| Branch rules on the server | Direct and forced pushes, merges without review | You, in the repository settings |
| Sandbox or container | Access to files and networks outside the project | You, per tool |
| Permission rules | Pushes and pull requests without asking | `guard` module |
| Guard hook | Accidental destructive commands and edits | `guard` module |

## What the guard does not do

The hook reads the command text. A script, an alias, a shell redirect or another program can do the
same thing unseen. Aliases set with `git -c` are expanded, aliases from a git configuration file are
not. A push without a branch name, or of `HEAD`, is checked against the checked out branch. The
guard cannot tell that branch after `cd`, `switch` or `checkout` in the same line, with a Git Bash
path in `git -C` or with `--git-dir`, and lets the push pass. Treat the guard as a seat belt and the
server rules as the wall.

The hook blocks the call when it fails in Claude Code from v2.1.295. Codex runs it only after a
person has trusted it, and lets the call pass if the hook cannot start, for example without `uv`. Read-only roles are enforced by the tool list in Claude Code. In Codex they
are an instruction, because subagents inherit the permissions of the session.

## Files that only a human edits

`human_owned_paths` in `.agents/policy.json` lists them. Besides the policy, hooks and checks, they
include the records of generated and installed files and the source of the Claude Code settings. An
agent that changed one of these could decide what a later `sync` or `install` overwrites or deletes,
or loosen its own permissions.

## Workflows

Actions are pinned to commits. Text from pull requests is never inserted into a shell command. The
evidence check runs from the base branch, so a pull request cannot loosen it. Do not switch the
agent review to `pull_request_target`, which would give forks access to secrets.

The `sync-check` workflow runs code from this template by its release tag, not by a commit. Whoever
can move a tag here can run code in the CI of those projects. The build also loads the current
`hatchling` from PyPI, which is not pinned. The job can only read the repository and has no secrets.
A pull request can change this workflow, so a review has to look at it.
