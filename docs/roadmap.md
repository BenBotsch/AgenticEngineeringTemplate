# Roadmap

State on 2026-12-21, after release 0.2.0. Remove an entry when it is done.

## Not verified

- No live Codex session has been run with the guard. A headless Claude Code session in a clone of a
  real project was denied `git reset --hard` on 2026-12-24.
- The update has run on throwaway projects and on a clone of a real one, not on a real one itself.
- The optional agent review has not run on any pull request.

To check the first, take a project with the guard installed and let a Codex session try
`git reset --hard`. The guard has to deny it.

## Repository settings

These are set on GitHub by the owner.

- Private vulnerability reporting is off, although [SECURITY.md](../SECURITY.md) points to it.
- `supply-chain` is not a required check, so a failed dependency audit does not block a merge.
- The agent review has no secret and stays off. See [Automation](automation.md).

## Next

Nothing is planned.

## Ideas

- Merge a project's own Codex and Gemini settings, as for Claude Code.
- Let an installed project check in CI that its generated files match the sources.
- Add adapters for further tools, such as GitHub Copilot. This needs a primary source in
  `data/tools.toml` first.

## Maintenance

- Pin the Python and uv versions in CI.
- Add `concurrency` groups to `agent-review.yml`, `landscape.yml` and `pr-evidence.yml`.
- Test that an interrupted write leaves the old file.
- Read the version in `tests/test_upgrade.py` from `pyproject.toml` instead of repeating it.
- Check the entries in `data/tools.toml` again by 2027-03-10.
