# Workflows

Choose the smallest form that fits. Every additional agent costs tokens and produces changes that
someone has to read.

| Situation | Form |
|---|---|
| Small or unclear task | One session, directly on `develop` |
| Broad search or a second opinion | One session with a read-only subagent |
| Independent tasks with separate files | One worktree and one session per task |
| Recurring, narrow task with a checkable result | [Automation](automation.md) |

## One task

1. **Plan** with the `plan-change` skill. A person settles the open decisions.
2. **Implement** step by step on `develop`, with tests. Use a branch only for a risky or long-running
   change.
3. **Verify** with `verify-change`. The result goes into the task or the pull request as
   evidence.
4. **Review** with the `reviewer` role in fresh context. Give it the diff and the intent, but not the
   author's reasoning, which would anchor it.
5. **Approve** by a person who has read the change, before the push or the merge.

## Parallel work

Worktrees separate files. They do not separate ports, databases, caches or design decisions. Split
tasks by files and settle shared interfaces first.

```sh
git worktree add ../my-project-search -b feature/search
claude --worktree search   # Claude Code creates the worktree itself
```

Limit the number of parallel tasks to what the team can review on the same day. Merge one branch at
a time and run the tests again after each merge, because two green branches can break each other.

## Orchestrators

[Orca](https://github.com/stablyai/orca) runs several agents in worktrees and shows their state and
diffs in one place. Because the rules live in the repository, they apply there as well. Before using
an orchestrator, check with which permission flags it starts each agent. A mode that skips
approvals belongs in a container or a virtual machine.

A coordinator that starts worker agents needs the same things as a person who delegates: a narrow
task, a fixed set of files, acceptance criteria and a limit on the number of workers. The
`implementer` role contains these limits.

## Keep instructions short

[One study of context files](https://arxiv.org/abs/2602.11988) found no general gain in task success
and an average cost increase of more than 20 percent. Agents followed the instructions, but
repository overviews did not help. `AGENTS.md` therefore holds commands, rules and pitfalls.
Workflows belong in skills, which are loaded when needed.
