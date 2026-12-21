# Contributing

The rules for humans and agents are the same and live in [AGENTS.md](AGENTS.md). Read them first.

1. Run `uv sync`, then change the source. `.claude/`, `.codex/`, `.gemini/` and
   `docs/tool-comparison.md` are generated: edit their source and run `uv run agentkit sync`.
2. Add a test with every change. A fix needs a test that fails without it.
3. Run the same checks as CI:
   `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest && uv run agentkit check`.
   `pytest` fails below 90 % coverage.
4. Open a pull request and fill in every section of the template. Keep it under 400 changed lines
   or add a size justification.
5. Changes to `.agents/policy.json`, `.agents/hooks/` and `.agents/checks/` need a human owner.

Commits follow Conventional Commits, in English.
