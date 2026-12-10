# Team playbook

These are working agreements to adopt or change, not findings.

## Ownership

- The person who opens a pull request is its author, whatever tool wrote the code.
- An agent is never the assignee, the approver or the only reviewer.
- `AGENTS.md`, `REVIEW.md` and `.agents/` are reviewed like production code, because one line there
  changes every later session. `CODEOWNERS` names who reviews them.

## Before the code

Agree on intent and acceptance criteria in the issue. Reviewing a plan of twenty lines is cheaper
than rejecting a diff of two thousand. Plans that change an interface or stored data get a second
pair of eyes before implementation.

## Review in three layers

| Layer | Finds | Decides |
|---|---|---|
| CI | Formatting, types, failing tests, missing evidence | Blocks the merge |
| Agent | Candidate defects against `REVIEW.md` | Nothing |
| Human | Wrong intent, poor design, missing knowledge in the team | Approves |

[A study of 278,790 review conversations](https://arxiv.org/abs/2603.15911) reports that human
reviewers add feedback on understanding, testing and knowledge transfer. An agent review therefore
comes before the human review and does not replace it.

The author handles agent findings first: fix them, or answer why they are wrong. A finding that is
wrong twice becomes a line in `REVIEW.md`.

## Pull requests

The template asks for intent, evidence, risk and agent involvement. The check limits a pull request
to 400 changed lines unless the author justifies more. That number is a starting point. Change it in
`.agents/policy.json` to what your team can read with care.

## Handoffs

Colleagues cannot see your chat. Whoever stops before the work is done uses the `handoff` skill and
puts the result in the issue or pull request. This also works between tools, for example from
Claude Code to Codex.

## Learning

In a regular retrospective, ask three questions. Which mistake did agents repeat? Which rule was
never needed? Which review took longest, and why? Add or delete lines accordingly. New colleagues
should regularly build something without delegating it, so that they can judge what agents deliver.
