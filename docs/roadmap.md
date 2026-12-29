# Roadmap

State on 2026-12-29, after release 0.3.0. Remove an entry when it is done.

## Not verified

- No live Codex session has been run with the guard. A headless Claude Code session in a clone of a
  real project was denied `git reset --hard` on 2026-12-24.
- The update has run on one real project, on 2026-12-29, from an installation without a record. An
  update of a real project that has `.agents/installed.json` has not been run.
- The optional agent review has not run on any pull request.

To check the first, take a project with the guard installed and let a Codex session try
`git reset --hard`. The guard has to deny it.

## Repository settings

These are set on GitHub by the owner.

- The agent review has no secret and stays off. See [Automation](automation.md).

## Next

Nothing is planned.

## Ideas

- Merge a project's own Codex and Gemini settings, as for Claude Code.
- Let an installed project check in CI that its generated files match the sources.
- Add adapters for further tools, such as GitHub Copilot. This needs a primary source in
  `data/tools.toml` first.

## Maintenance

- Check the entries in `data/tools.toml` again by 2027-03-10.
