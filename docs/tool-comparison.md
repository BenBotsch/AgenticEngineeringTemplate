# Tool comparison

<!-- Generated from data/tools.toml by `agentkit sync`. Do not edit. -->

Each cell states what the linked primary source said on the check date. These tools change within
weeks, so `agentkit check --max-age-days 90` fails when an entry gets too old.

## Coding agents

| Aspect | Claude Code | Codex | Gemini CLI | GitHub Copilot |
|---|---|---|---|---|
| Project instructions | Reads `CLAUDE.md`. Reads `AGENTS.md` directly since v2.1.277, but by default only if no project `CLAUDE.md` or `CLAUDE.local.md` exists. `@AGENTS.md` imports it | Reads `AGENTS.md` from the project root down to the working directory. `AGENTS.override.md` wins per directory. Combined limit of 32 KiB by default | Reads `GEMINI.md`. `context.fileName` in `settings.json` switches it to `AGENTS.md` | Reads `AGENTS.md`. The nearest file in the directory tree takes precedence |
| Project skills | `.claude/skills/` | `.agents/skills/` | not checked | not checked |
| Project subagents | Markdown in `.claude/agents/`, with own tool list and optional worktree | TOML in `.codex/agents/`. They inherit the permissions of the session, so a read-only role is only an instruction | not checked | not checked |
| Hooks | `.claude/settings.json`. A failing hook lets the call pass unless `onFailure` is `block` (v2.1.295) | `.codex/hooks.json`. Each new or changed hook is skipped until a person trusts it with `/hooks` | not checked | not checked |
| Permissions | Allow, ask and deny rules per tool, plus permission modes and a sandbox | Sandbox mode and approval policy, plus experimental command rules. `.agents` and `.codex` are read-only in the `workspace-write` sandbox | not checked | not checked |
| Pull request review | Managed Code Review for Team and Enterprise, `/code-review` locally, or a GitHub Action. Reads `REVIEW.md` | Automatic or with a mention on GitHub, or a GitHub Action. Reads a `Code Review Rules` section in `AGENTS.md` | not checked | not checked |
| Parallel work | `--worktree`, subagents, and experimental agent teams that are off by default | Subagents, started on request or by project and skill instructions | not checked | not checked |

## Orchestration and automation

| Tool | What it adds | Watch out for |
|---|---|---|
| Orca | Open-source (MIT) desktop app that runs Claude Code, Codex and other agents in parallel worktrees. Notes on diff lines go back to the agent, and a coordinator can start workers | It adds no rules of its own to the project. Check with which permission flags it starts each agent |
| GitHub Agentic Workflows | Compiles Markdown with frontmatter into GitHub Actions. Agent jobs are read-only by default, and separate jobs apply validated writes | Versions from 0.83.3 up to, but not including, 0.85.4 were retired after a security vulnerability. Review the generated lock file like code |

## Sources

| Tool | Checked | Sources |
|---|---|---|
| Claude Code | 2026-12-10 | [1](https://code.claude.com/docs/en/memory), [2](https://code.claude.com/docs/en/skills), [3](https://code.claude.com/docs/en/sub-agents), [4](https://code.claude.com/docs/en/hooks), [5](https://code.claude.com/docs/en/permissions), [6](https://code.claude.com/docs/en/code-review), [7](https://code.claude.com/docs/en/worktrees), [8](https://code.claude.com/docs/en/agent-teams) |
| Codex | 2026-12-10 | [1](https://learn.chatgpt.com/docs/agent-configuration/agents-md), [2](https://learn.chatgpt.com/docs/build-skills), [3](https://learn.chatgpt.com/docs/agent-configuration/subagents), [4](https://learn.chatgpt.com/docs/hooks), [5](https://learn.chatgpt.com/docs/agent-approvals-security), [6](https://learn.chatgpt.com/docs/agent-configuration/rules), [7](https://learn.chatgpt.com/docs/third-party/github) |
| Gemini CLI | 2026-12-10 | [1](https://github.com/google-gemini/gemini-cli/blob/main/docs/cli/gemini-md.md) |
| GitHub Copilot | 2026-12-10 | [1](https://docs.github.com/en/copilot/how-tos/configure-custom-instructions/add-repository-instructions) |
| Orca | 2026-12-10 | [1](https://github.com/stablyai/orca) |
| GitHub Agentic Workflows | 2026-12-10 | [1](https://github.com/github/gh-aw) |
