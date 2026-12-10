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
same thing unseen. `git push` without a branch name is not recognised as a push to a protected
branch, which is why pushes also require approval. Treat the guard as a seat belt and the server
rules as the wall.

The hook blocks the call when it fails in Claude Code from v2.1.295. Codex runs it only after a
person has trusted it, and lets the call pass if the hook cannot start, for example without `uv`. Read-only roles are enforced by the tool list in Claude Code. In Codex they
are an instruction, because subagents inherit the permissions of the session.

## Workflows

Actions are pinned to commits. Text from pull requests is never inserted into a shell command. The
evidence check runs from the base branch, so a pull request cannot loosen it. Do not switch the
agent review to `pull_request_target`, which would give forks access to secrets.
