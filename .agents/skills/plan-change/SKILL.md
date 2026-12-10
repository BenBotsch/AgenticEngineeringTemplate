---
name: plan-change
description: Turns a request into a short, checkable plan before any code is written. Use for changes that touch several files, a public interface or stored data. Do not use for one-line fixes.
---

# Plan a change

1. Restate the goal in one sentence and list what is out of scope.
2. Read the affected code and its tests. Look for an existing solution to extend.
3. Write acceptance criteria. Each one names the command or observation that proves it.
4. Split the work into steps that can each be reviewed alone. Mark steps that touch the same files,
   because they cannot run in parallel.
5. List decisions that only a human can take, each with your recommendation.

Stop after the plan if it contains an open decision, a change to stored data or a new dependency.
Otherwise continue with the first step.
