---
name: verify-change
description: Collects evidence that a change works before it is called done. Use before a commit, a pull request or a statement such as "fixed" or "tests pass".
---

# Verify a change

1. Read the full diff, including untracked files. Remove debugging code and unrelated edits.
2. Run the test and lint commands from `AGENTS.md`. Do not guess commands.
3. For a bug fix, show that the new test fails without the fix and passes with it.
4. Exercise the changed behaviour once the way a user would.
5. Compare the result with every acceptance criterion.

Report a table with the columns criterion, command and result. List skipped checks with the reason.
If a check fails, report the failure. Do not weaken the check.
