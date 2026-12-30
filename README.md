<div align="center">

# Agentic Engineering Template

**One set of rules, workflows and roles for every coding agent on the team.**

[![CI](https://github.com/BenBotsch/AgenticEngineeringTemplate/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/BenBotsch/AgenticEngineeringTemplate/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/tag/BenBotsch/AgenticEngineeringTemplate?label=release&sort=semver)](https://github.com/BenBotsch/AgenticEngineeringTemplate/releases)
![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776ab?logo=python&logoColor=white)
![runtime dependencies 0](https://img.shields.io/badge/runtime%20dependencies-0-1baf7a)
![agents Claude Code | Codex | Gemini CLI](https://img.shields.io/badge/agents-Claude%20Code%20%7C%20Codex%20%7C%20Gemini%20CLI-6f42c1)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

[Workflows](docs/workflows.md) · [Security](docs/security.md) · [Roadmap](docs/roadmap.md) · [Portfolio](https://portfolio.bennybotsch.workers.dev/en/)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme/banner-dark.svg">
  <img src="docs/readme/banner.svg" alt="Five steps: write rules, skills and roles once, generate the adapters for each tool, deny risky commands, collect evidence for every change, review with fresh context and a human decision.">
</picture>

</div>

A modular template for teams that write software together with coding agents. Rules, workflows and
roles are written once under `AGENTS.md` and `.agents/`. A small command line tool generates the
files that Claude Code, Codex and Gemini CLI expect, and CI fails when they drift apart.

For a new repository with governance, CI and a setup tool, see
[UniversalProjectTemplate](https://github.com/BenBotsch/UniversalProjectTemplate).

## Contents

- [Overview](#overview)
- [How it works](#how-it-works)
- [Installation](#installation)
- [Usage](#usage)
  - [Add it to a project](#add-it-to-a-project) · [Check for drift](#check-for-drift) ·
    [Update](#update)
- [Results](#results)
- [Limits](#limits)
- [Documentation](#documentation)
- [Project layout](#project-layout)
- [Development](#development)
- [License](#license)

## Overview

| Module | What you get |
|---|---|
| `core` | `AGENTS.md` as the single source, with adapters for Claude Code and Gemini CLI |
| `review` | `REVIEW.md`, the review rules for humans and agents |
| `skills` | Workflows for planning, verifying, reviewing and handing off |
| `roles` | Subagents for searching, implementing and reviewing |
| `guard` | A hook that denies destructive git commands and edits of protected files |
| `evidence` | A pull request template and a check for intent, evidence and accountability |
| `agent-review` | An optional review by Claude Code or Codex in GitHub Actions |
| `sync-check` | A GitHub Actions workflow that fails when generated files do not match their sources |

A module brings the modules it needs. Start with `core` and add others when you miss them.

## How it works

```mermaid
flowchart LR
    rules["AGENTS.md"] --> sync["agentkit sync"]
    agents[".agents/<br/>skills, roles, policy"] --> sync
    sync --> claude[".claude/"]
    sync --> codex[".codex/"]
    sync --> gemini[".gemini/"]
    claude --> check{{"agentkit check<br/>in CI"}}
    codex --> check
    gemini --> check
```

`AGENTS.md` and `.agents/` are the only files you edit. `sync` writes the files for each tool, and
`check` compares them with their sources.

## Installation

You need git and [uv](https://docs.astral.sh/uv/).

```sh
git clone https://github.com/BenBotsch/AgenticEngineeringTemplate.git
cd AgenticEngineeringTemplate
uv sync
```

## Usage

### Add it to a project

Run this in the clone of the template:

```sh
uv run agentkit install ../my-project --modules core,skills,guard
```

An existing `AGENTS.md`, `CLAUDE.md`, `REVIEW.md` or `.agents/policy.json` is kept. For any other file
with different content, the command stops without writing anything.

With `guard`, an existing `.claude/settings.json` moves to `.agents/claude-settings.json`. From then
on `sync` generates the settings from that file and the guard's rules, so change them there. Existing
Codex and Gemini settings are not merged yet.

Afterwards:

1. Replace every `TODO` in `AGENTS.md`.
2. Set your protected branches in `.agents/policy.json`.
3. Run `uv run agentkit --root ../my-project sync`, then the same with `check`.
4. With `guard`, start Codex once and trust the hook with `/hooks`. Codex skips it until then.

### Check for drift

`check` compares every generated file with its source. After an edit by hand it fails:

```console
$ uv run agentkit --root ../my-project check
.claude/skills/handoff/SKILL.md: out of date, run 'agentkit sync'
```

When everything matches, it prints `All checks passed.` The module `sync-check` runs the same
command in GitHub Actions.

### Update

Pull the template and run `install` again. `--modules` is only needed to add some.
`.agents/installed.json` records what was installed, so commit it. Files you have not touched are
updated or removed with the template, and your changes stay. `--dry-run` shows what a run would do.
A project installed with 0.1.0 has no record yet, so pass all its modules in `--modules` once.

Generated files are rewritten from their sources. `.agents/generated.json` stores a hash of each, so
`sync` and `install` write nothing when one was edited by hand. Move the change into its source, then
delete the file and run again. For `.claude/settings.json` the source is
`.agents/claude-settings.json`.

Up to version 0.2.0 there are no hashes, so the first run after that overwrites hand edits. Move them
into the sources before it.

If both sides changed a file, the command lists it and writes nothing. `--keep <file>` keeps your
version until the template changes that file again. To take the template's version instead, delete
yours and run again. A deleted module file comes back.

Your `.agents/policy.json` is never updated. The command notes entries that the template has and
yours lacks. Add them yourself. Coming from 0.1.0, these are three files in `human_owned_paths` that
the guard does not protect until you do.

## Results

With `core,skills,guard`, the project has these files afterwards:

```text
AGENTS.md, REVIEW.md            your rules, the single source
CLAUDE.md                       points Claude Code to AGENTS.md
.agents/                        skills, guard hook, policy, record of the installation
.claude/, .codex/, .gemini/     generated for each tool
```

## Limits

The guard is a hook, not a sandbox. [Security](docs/security.md) lists what it does not catch, and
the [roadmap](docs/roadmap.md) lists what has not been verified yet.

## Documentation

- [Tool comparison](docs/tool-comparison.md) shows how Claude Code, Codex and others differ.
- [Workflows](docs/workflows.md) covers working alone, in parallel and with an orchestrator.
- [Team playbook](docs/team-playbook.md) covers ownership, reviews and handoffs with colleagues.
- [Automation](docs/automation.md) covers CI, agent reviews and scheduled jobs.
- [Security](docs/security.md) states what the guard does and does not protect.
- [ADR-001](docs/adr/ADR-001-one-source.md) explains why adapters are generated.
- [ADR-002](docs/adr/ADR-002-updates.md) explains how updates treat your changes.
- [Roadmap](docs/roadmap.md) lists open points and planned work.

## Project layout

```text
.agents/         skills, roles, hooks, checks and policy, the source of all adapters
src/agentkit/    command line tool that generates, checks and installs
templates/       files that an installation starts from
data/            facts about the tools with source and check date
docs/            guides, decisions, roadmap
tests/           tests of the tool, the guard and the checks
```

## Development

```sh
uv run pytest
uv run ruff check . && uv run ruff format --check . && uv run mypy
uv run agentkit check
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for the workflow and [SECURITY.md](SECURITY.md) to report a
vulnerability. The rules for contributors and coding agents are in [AGENTS.md](AGENTS.md).

## License

MIT, see [LICENSE](LICENSE).
