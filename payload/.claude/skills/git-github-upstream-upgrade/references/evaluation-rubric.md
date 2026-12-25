# Evaluation Rubric

Use this rubric to decide whether an upstream change should be merged as-is, adapted, isolated into a later lane, or skipped.

## Classification

- `merge`
  - Low-risk correctness fix
  - Clear observability improvement
  - Small config or example update that matches accepted local behavior
- `adapt`
  - Valuable idea, but upstream code does not fit local structure
  - Useful feature bundled with unrelated files or partial churn
  - Fix depends on APIs or conventions that differ locally
- `already-present`
  - Equivalent behavior already exists under a different implementation
  - Current branch already solved the same bug or edge case
- `skip`
  - Risk outweighs current lane value
  - Patch expands scope beyond the user's request
  - Toolchain or dependency churn is unjustified

## Positive Signals

- Fixes deadlocks, races, lost acks, protocol correctness, or state corruption
- Reduces noisy logs without hiding actionable failures
- Improves persisted-state recovery or startup reliability
- Adds tests for a previously uncovered regression
- Makes configuration safer or more explicit without changing defaults unexpectedly

## High-Risk Signals

- Raises the minimum language or toolchain version
- Bumps core libraries with wide transitive impact
- Changes default protocol validation or backpressure behavior
- Loosens auth, ACL, or security-sensitive checks
- Cross-cuts multiple subsystems in one patch
- Includes CI workflow, release, lockfile, or formatting churn unrelated to the feature

## Dependency Lane Rules

- Put dependency and toolchain updates in a dedicated lane.
- Require a concrete reason:
  - security fix
  - required by accepted feature
  - bugfix unavailable in current version
- Capture:
  - old version
  - new version
  - compatibility risk
  - validation commands

## Validation Matrix

- Happy path:
  - core feature still works
- Boundary:
  - new edge case or restored behavior is covered
- Error path:
  - failure mode remains explicit and non-silent
- State transition:
  - reconnect, shutdown, restart, session takeover, migration, or persistence paths still behave correctly

## Reporting Format

Record each candidate in a short ledger:

```text
- PR #123 / compare chunk X
  - Decision: merge | adapt | already-present | skip
  - Why: one-sentence justification
  - Files: saved diff path or local files touched
  - Validation: command or test added
```
