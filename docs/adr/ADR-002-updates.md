# ADR-002: Updates never overwrite project changes

Status: accepted, 2026-12-21

## Context

Version 0.1.0 could only install into a project. It stopped as soon as an installed file differed,
and it could not tell a change in the template from a change in the project.

## Decision

`install` records the version, the modules and a hash of every module file in
`.agents/installed.json`. A later run compares the record, the project and the template:

| Project file | Template file | Result |
|---|---|---|
| Unchanged | Changed | Updated |
| Changed | Unchanged | Kept |
| Changed | Changed | Conflict, nothing is written |
| Missing | Present | Added or restored |
| Unchanged | Removed | Deleted |
| Changed | Removed | Kept |

- `--keep <file>` settles a conflict until the template changes that file again.
- `AGENTS.md`, `CLAUDE.md`, `REVIEW.md` and `.agents/policy.json` belong to the project and are only
  written when missing. The command notes entries that the template's policy has and the project's
  lacks.
- An existing `.claude/settings.json` moves to `.agents/claude-settings.json`, see
  [ADR-001](ADR-001-one-source.md).
- `.agents/installed.json`, `.agents/generated.json` and `.agents/claude-settings.json` are
  human-owned, because their content decides what a later run overwrites or deletes.

## Consequences

A project installed with 0.1.0 has no record. Its first update needs `--modules`, and every module
file that differs from the template is a conflict. There is no separate migration.

A security rule that the template adds to the policy does not reach installed projects by itself. A
person has to copy it.

The record covers module files only. For generated files, `.agents/generated.json` maps each path to
the hash of what was written. `sync` and `install` stop without writing when such a file was edited
and would be overwritten or deleted. A lock file up to version 0.2.0 is a list without hashes. It is
accepted and replaced on the next run, which cannot recognize edits.
