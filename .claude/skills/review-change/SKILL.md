---
name: review-change
description: Reviews a diff or pull request for defects against REVIEW.md. Use when asked to review code or to give a second opinion on a change. Reports findings and edits nothing.
---

# Review a change

1. Read `REVIEW.md` and the stated intent. Do not read the author's reasoning before your first pass.
2. Read the diff, then the callers and tests of the changed code.
3. For each suspected defect, write down the triggering input and the wrong result. Try to disprove
   it. Drop it if you cannot name both.
4. Check that the evidence given by the author covers the change.

Report each finding with `file:line`, severity, trigger and result, most severe first. If nothing
remains, say so and name what you did not check. You do not approve. A human does.
