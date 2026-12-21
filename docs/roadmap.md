# Roadmap

State on 2026-12-21, after release 0.2.0. Remove an entry when it is done.

## Not verified

- No live Claude Code or Codex session has been run with merged settings and the guard.
- The update has only been run on throwaway projects, not on a real one.
- The optional agent review has not run on any pull request.

To check the first two, take a project with a clean git state, run `install` with `--dry-run`, then
without it, and let an agent session try `git reset --hard`. The guard has to deny it.

## Repository settings

These are set on GitHub by the owner.

- Private vulnerability reporting is off, although [SECURITY.md](../SECURITY.md) points to it.
- `supply-chain` is not a required check, so a failed dependency audit does not block a merge.
- The agent review has no secret and stays off. See [Automation](automation.md).

## Next

1. **Keep hand edits in generated files.** `sync` and `install` overwrite an edited generated file
   and only list its path among the changes. `agentkit check` reports such a file as out of date,
   but nothing stops the overwrite. Storing a hash per file in `.agents/generated.json` would let
   both commands stop instead. `_locked` in `adapters.py` expects a list today. `guard.py` only
   iterates the entries, so a mapping from path to hash keeps installed guards working. Existing
   lists have no hashes and need a rule.
2. **Close guard gaps.** `git push origin HEAD` on a protected branch and aliases set with `git -c`
   pass. `timeout 5 echo git reset --hard` is denied although it only prints. A human owns the hook,
   so the change is a proposed patch.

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
