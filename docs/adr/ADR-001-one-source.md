# ADR-001: One source, generated adapters

Status: accepted, 2026-12-10

## Context

`AGENTS.md` is read by many agents, and the `SKILL.md` format is shared. Locations for skills,
subagents, hooks and permissions still differ between tools. Copies maintained by hand drift apart.
Symbolic links need extra rights on Windows and cannot translate formats.

## Decision

`AGENTS.md` and `.agents/` are the source. `agentkit sync` writes the adapters, which are committed so
that a fresh clone works without a build step. `.agents/generated.json` lists them. The tool
overwrites and deletes only listed files. CI runs `agentkit check`.

## Consequences

A change to a skill appears twice in a diff. Features that only one tool offers are not modelled and
belong in that tool's own files, next to the generated ones. `.claude/settings.json` is the
exception: a project keeps its own settings in `.agents/claude-settings.json`, and `sync` adds the
guard's rules to them (since 2026-12-21).
