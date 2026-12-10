# Review rules

Report a finding only if you can name the input or state that triggers it and the wrong result.

## Severity

- **Important**: wrong results, data loss, a security hole, a broken public interface, or a changed
  behaviour without a test.
- **Nit**: everything else. Report at most three.

## Always check

- The change does what the pull request states, and nothing beyond it.
- The evidence in the pull request matches the change. A claim without a command is a finding.
- New tests fail without the change.
- No test, check or permission was weakened to get a green build.
- Text from users, issues or the web does not reach a shell, a query or a prompt unchecked.

## Skip

- Formatting and anything else the linters in CI already enforce.
- Generated files. Review their source instead.
