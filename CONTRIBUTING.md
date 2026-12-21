# Contributing

The rules for humans and agents are the same and live in [AGENTS.md](AGENTS.md). Read them first.

1. Run `uv sync`, then change the source. `.claude/`, `.codex/`, `.gemini/` and
   `docs/tool-comparison.md` are generated: edit their source and run `uv run agentkit sync`.
2. Add a test with every change. A fix needs a test that fails without it.
3. Run the same checks as CI:
   `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest && uv run agentkit check`.
   `pytest` fails below 90 % coverage.
4. Commit to `develop`. Use a branch and a pull request only for a risky or long-running change or
   for parallel work on the same files. Then fill in every section of the pull request template and
   keep it under 400 changed lines or add a size justification.
5. Changes to `.agents/policy.json`, `.agents/hooks/` and `.agents/checks/` need a human owner.

Commits follow Conventional Commits, in English, without a `Co-Authored-By` trailer or a tool
signature.

## Release

Work happens on `develop`. `main` holds releases.

1. On `develop`, set the version in `pyproject.toml`, run `uv lock` and update the version that
   `tests/test_upgrade.py` expects.
2. Open a pull request `chore: release X.Y.Z` from `develop` to `main`.
3. After the merge and a green CI run on `main`, set the annotated tag `vX.Y.Z` on the merge commit
   and push it.
4. Publish a GitHub release for the tag. Name the changes, the steps to update and the known
   limitations.
