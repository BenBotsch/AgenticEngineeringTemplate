# Automation

Automate a task only if its result can be checked and a wrong result does little harm. Let the agent
propose and let deterministic code or a person decide.

| Workflow | Trigger | Agent | Default |
|---|---|---|---|
| `ci.yml` | Push, pull request | No | On |
| `pr-evidence.yml` | Pull request | No | On |
| `landscape.yml` | Weekly | No | On |
| `sync-check.yml` | Push, pull request | No | On, in projects with the module |
| `agent-review.yml` | Pull request opened or ready | Claude Code or Codex | Off |

`ci.yml` and `landscape.yml` belong to this repository and are not part of a module.
`sync-check.yml` only runs in projects that install the `sync-check` module.

## Check the generated files

`sync-check.yml` runs `agentkit check` in the project's CI. It fails when a generated file does not
match its source, and also on problems in the sources, such as a `TODO` left in `AGENTS.md`. To fix
the first, run `agentkit sync` and commit the result. If your clone of the template is newer than the
installed version, run `install` first, because the newer version may render the files differently.

The workflow reads the version from `.agents/installed.json` and runs the release with that tag, so
an update of the project also updates the check. It needs access to GitHub and PyPI, but no token.
If you install from an unreleased state of the template, the check still uses the last release with
that version number and can report differences that are none. If you install from a fork, change the
address in the workflow and create the tags there.

## Relax the confirmation

`pr-evidence.yml` fails while the box under "Accountability" is empty. If one person writes and
merges alone, you can set the repository variable `PR_CONFIRMATION` to `warn`. The empty box is then
only a warning, so nothing stops a merge of code that nobody has read. Missing sections and an
oversized change still fail. The check script comes from the base branch, so the variable has no
effect until that branch has a version of the script that reads it.

## Turn on the agent review

1. Add the repository secret `ANTHROPIC_API_KEY` or `OPENAI_API_KEY`.
2. For Claude Code, install the Claude GitHub App in the repository.
3. Set the repository variable `AGENT_REVIEW` to `claude` or `codex`.

Each review costs API usage. It runs once when a pull request is opened or marked ready, and skips
drafts and forks. It has no write access to the code. With Codex, a separate job without an agent
posts the comment.

## Add your own

Good candidates are triage of new issues, a summary of failed CI runs and a report on outdated
documentation. [GitHub Agentic Workflows](https://github.com/github/gh-aw) describes such jobs in
Markdown and separates the read-only agent from the job that writes. Every automation needs an
owner, a time limit, a cost limit and a way to turn it off.
