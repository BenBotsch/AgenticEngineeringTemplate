# Security policy

## Reporting a vulnerability

Do not open a public issue. Use GitHub's private vulnerability reporting under the
repository's **Security** tab ("Report a vulnerability"). If that option is not shown, ask the
owner in `.github/CODEOWNERS` for a private channel first. Do not post details before then.

Say what you did, what you expected and what happened. A report is easier to act on with the
command, the input and the version of `agentkit`.

## Scope

The template ships a guard hook, permission rules and workflows. [docs/security.md](docs/security.md)
states what they protect and what they do not. The guard catches mistakes and is no security
boundary, so a way around it is a known limit and not a vulnerability. A way to make a workflow
run text from a pull request as a command, to leak a secret or to loosen the evidence check from
a pull request is in scope.

## Supported versions

Only the latest commit on `main` receives fixes.
