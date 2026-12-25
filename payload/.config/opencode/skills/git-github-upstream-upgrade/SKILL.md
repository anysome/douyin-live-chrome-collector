---
name: git-github-upstream-upgrade
description: Selective diff-driven migration and upgrade workflow for any GitHub-hosted project. Use when Codex needs to inspect upstream repositories, open pull requests, compare branches or tags, collect raw diffs, decide which changes are worth porting, adapt them to a local codebase, validate results, and commit atomic upgrades without blindly syncing everything.
license: MIT
user-invocable: true
---

# GitHub Upstream Upgrade

## Overview

Use this skill to upgrade or migrate any GitHub project by collecting upstream change artifacts, triaging them by value and risk, selectively applying only the worthwhile parts, validating locally, and documenting both accepted and rejected updates.

Prefer this skill when the user wants any of the following:

- selectively review or port upstream changes into a fork or long-lived branch
- review open GitHub PRs and selectively absorb useful fixes or features
- migrate improvements from another GitHub repository, branch, tag, or compare range
- upgrade an adopted codebase without blindly pulling CI, toolchain, dependency, or behavior churn

## Quick Start

1. Lock the target repository path, the upstream GitHub repo slug, and the migration scope.
2. Save raw upstream artifacts into a temp directory before editing local code.
3. Build a decision log that classifies each candidate as `merge`, `adapt`, `already-present`, or `skip`.
4. Apply one lane at a time with atomic commits.
5. Run targeted validation after each lane and full validation before finishing.

## Minimal Invocation Template

Use this when the user only gives `repo + scope + constraints` and wants the workflow to start immediately.

```yaml
repo_path: .
upstream_repo: owner/repo
scope:
  mode: open-prs | pr-list | compare | release-diff
  value: open | 101,104,120 | main...feature-branch | v1.4.2...v1.5.0
constraints:
  accept: low-risk-bugfixes | moderate-feature-expansion | broad-upgrade
  no_toolchain_bump: true
  no_new_dependencies: true
  no_ci_changes: true
  preserve_dirty_worktree: true
deliverable:
  save_artifacts_to: /tmp/upstream-bundle
  commit_each_lane: true
```

Natural-language shortcut:

```text
Use $git-github-upstream-upgrade for repo <owner/repo>.
Scope: <open-prs | pr-list | compare | release-diff> = <value>.
Constraints: <comma-separated constraints>.
Apply only beneficial changes, save raw diffs to a temp directory, validate locally, and commit atomically.
```

Examples:

- `Use $git-github-upstream-upgrade for repo cli/cli. Scope: open-prs = open. Constraints: low-risk bugfixes only, no toolchain bump, no CI changes.`
- `Use $git-github-upstream-upgrade for repo hashicorp/terraform. Scope: pr-list = 36120,36144. Constraints: moderate feature expansion, preserve dirty worktree, no new dependencies unless required.`
- `Use $git-github-upstream-upgrade for repo owner/project. Scope: compare = v2.3.0...v2.4.0. Constraints: broad upgrade, isolate dependency churn, save artifacts to /tmp/project-upgrade.`
- `Use $git-github-upstream-upgrade for repo owner/project. Scope: compare = main...fork:feature-branch. Constraints: only port the positive subset and skip risky default changes.`

## Inputs To Lock

- Local target repo path and working branch
- Upstream repo slug in `owner/repo` form
- Upgrade scope:
  - open PRs
  - specific PR numbers
  - branch/tag compare
  - selected release notes
- Acceptance bar:
  - low-risk bugfixes only
  - moderate feature expansion
  - broad upgrade with dependency churn
- Constraints:
  - no toolchain bump
  - no new dependencies
  - no CI workflow changes
  - preserve existing dirty worktree
  - keep current public API or config shape

## Workflow

### 1. Stabilize the local baseline

- Inspect `git status` and identify unrelated dirty files.
- Preserve unrelated user changes; never revert them unless explicitly asked.
- Detect the repo's validation commands from existing conventions:
  - tests
  - build
  - lint
  - typecheck
- If the repo already contains in-progress migration commits, continue from them instead of replaying work.

### 2. Collect upstream artifacts before editing

- Prefer raw GitHub artifacts over summaries.
- For open PR review, run `scripts/fetch_open_pr_diffs.py` to save metadata and `.diff` files locally.
- For branch or tag upgrades, run `scripts/fetch_compare_bundle.py` to save compare metadata and raw diff.
- Save artifacts into a temp directory and keep absolute paths in notes.
- Build a short local report that links:
  - source PR or compare URL
  - saved diff path
  - initial risk label

### 3. Triage every candidate change

- Read the diff, not just the PR title.
- Classify each candidate as one of:
  - `merge`: directly beneficial and low risk
  - `adapt`: worthwhile, but needs local rewrite or partial import
  - `already-present`: equivalent behavior already exists locally
  - `skip`: risk, scope, or churn exceeds current lane
- Read [references/evaluation-rubric.md](references/evaluation-rubric.md) whenever the benefit or risk is non-obvious.
- Record why a change is skipped. A good skip reason is part of the deliverable.

### 4. Split work into migration lanes

- Separate changes into lanes before editing:
  - correctness and bugfixes
  - dependency and toolchain upgrades
  - config and example updates
  - feature expansion
  - refactors
- Never combine dependency churn with behavior changes in one commit unless the repo cannot be built otherwise.
- Strip unrelated files from otherwise good upstream diffs:
  - CI workflows
  - lockfile noise
  - formatting-only edits
  - toolchain directives
  - generated files outside the accepted scope
- If the upstream patch does not apply cleanly, re-derive the minimal local change instead of forcing the patch in.

### 5. Apply selectively

- Preserve local naming, comments, directory layout, and compatibility boundaries.
- Keep public API and configuration changes explicit.
- For partially useful PRs, import only the beneficial subset and leave the rest out.
- Prefer manual adaptation over `git cherry-pick` when the local branch has diverged materially.
- When adding a new exported API, update comments and any nearby docs or examples.

### 6. Validate in layers

- Run the narrowest useful validation after each lane:
  - touched package tests
  - integration tests for the changed flow
  - smoke run for examples or CLI config paths
- Run full repo validation before finalizing:
  - full test suite
  - build
  - lint or typecheck if the repo uses them
- If a new script is bundled with this skill, run it against a real public repo at least once before trusting it.

### 7. Commit and report

- Use one atomic commit per lane.
- Prefer Conventional Commits.
- End with a short report that includes:
  - accepted updates
  - skipped updates and reasons
  - validation commands and results
  - residual risks
  - next suggested migration lane

## Guardrails

- Do not blindly import a newer `go`, `node`, `python`, or toolchain directive.
- Treat protocol validation, auth, concurrency, persistence, defaults, backpressure, and cross-module state restoration as high-risk changes.
- Isolate dependency upgrades into their own lane, even when they originate inside a feature PR.
- Do not overwrite repository-specific workflows with upstream CI by default.
- If a change only affects docs or examples, merge it only when the underlying feature is already accepted locally.

## Boundary With `git-fork-upstream-sync`

- Use this skill for diff-driven, selective migration where upstream changes must be triaged, partially adapted, or split into lanes.
- Use `git-fork-upstream-sync` when the main task is remote wiring, upstream branch detection, sync-branch creation, history-preserving merge or rebase, tag sync, or directory overlay sync.
- Keep both skills separate and compose them when needed:
  - `git-fork-upstream-sync` first if the repo needs remote or branch-level synchronization.
  - `git-github-upstream-upgrade` next if the repo needs selective PR or compare review before absorbing changes.
- Do not merge the two workflows unless one skill can still stay precise about which mode to choose without loading irrelevant Git history instructions.

## Use The Bundled Resources

### scripts/

- `scripts/fetch_open_pr_diffs.py`
  - Use this first when the scope is open PRs or a selected PR list.
  - It saves PR metadata, raw diffs, and a local summary file.
  - Example:
    ```bash
    python skills/domains/devops/git-github-upstream-upgrade/scripts/fetch_open_pr_diffs.py mochi-mqtt/server /tmp/mochi-prs
    python skills/domains/devops/git-github-upstream-upgrade/scripts/fetch_open_pr_diffs.py cli/cli /tmp/cli-prs --numbers 101,104,120
    ```
- `scripts/fetch_compare_bundle.py`
  - Use this when the scope is a branch compare, tag upgrade, fork branch migration, or release-to-release diff.
  - It saves compare metadata, raw diff, and a local summary file.
  - Example:
    ```bash
    python skills/domains/devops/git-github-upstream-upgrade/scripts/fetch_compare_bundle.py mochi-mqtt/server main...couchbasedeps:StoredClientByID-hook /tmp/mochi-compare
    python skills/domains/devops/git-github-upstream-upgrade/scripts/fetch_compare_bundle.py cli/cli v2.57.0...v2.58.0 /tmp/cli-release-compare
    ```

### references/

- Read [references/evaluation-rubric.md](references/evaluation-rubric.md) before deciding whether to merge, adapt, or skip a non-trivial change.
- Use it especially when reviewing:
  - dependency bumps
  - storage or persistence changes
  - concurrency fixes
  - protocol validation changes
  - behavior-default flips

## Expected Deliverable

- A temp directory containing saved upstream artifacts
- A concise migration report with accepted and rejected items
- Local code changes grouped by lane
- Validation evidence
- Atomic commits or a clear reason why commit was deferred
