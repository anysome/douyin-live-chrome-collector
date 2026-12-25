---
name: git-mirror-release
description: Mirror the current local git repository into a temporary clone of a target GitHub repository, then clean process documentation, repair documentation links, analyze reachable tags and public API changes, write a Chinese release summary, commit, tag, and push the target branch plus tags. Use when Codex is asked to do workflows like `$git-mirror-release https://github.com/owner/repo`, publish the current repo into another GitHub repo through a clean temporary clone, or force-update a release tag after release-fix commits.
license: MIT
user-invocable: true
allowed-tools: Bash, Read, Write, Glob, Grep
argument-hint: <target-github-url> [--source <path>] [--branch <branch>]
---

# Publish Mirror Release

Use this skill when the user wants one-shot release work through a clean temporary clone of a GitHub repository instead of pushing directly from the current working repository.

This skill assumes the current repository is the source of truth unless the user explicitly names another source path. It mirrors the source into a temporary clone, cleans process docs, repairs markdown references, decides the next semantic version intelligently, writes a Chinese summary, commits, tags, and pushes.

## Quick Start

- First GitHub URL in the user request is the target repository to publish into.
- Source path is optional. If omitted, use the current git repository root.
- Target branch is optional. If omitted, use the remote default branch from the cloned target repository.
- Always use three-part semantic versions such as `v1.2.3`.
- Unless the user explicitly asks for a major-version change, do not proactively change the first version number.
- Choose the second or third version number yourself based on the actual impact of the change.
- Default output language for the release summary and commit message is Chinese.
- Tag updates are allowed to be force-pushed when the release tag must move to a follow-up fix commit.

## Workflow

### 1. Prepare the Temporary Release Workspace

Run the workspace preparation script first:

```bash
python scripts/prepare_release_workspace.py <target-repo-url> --json
```

If the user supplied a source path or branch, pass `--source <path>` and `--branch <branch>`.

This script:

- clones the target repository into a temporary directory
- detects the source repository root
- discovers the remote default branch
- checks out the target branch
- clears the temporary worktree but keeps `.git`
- copies tracked and unignored source files into the temporary clone

Then switch your working directory to the reported `temp_dir`. Make all further analysis, editing, commits, tags, and pushes there.

See `references/workflow.md` for the operating model and safety assumptions.

### 2. Classify Documentation Globally

Use the candidate finder as a first-pass filter:

```bash
python scripts/find_process_doc_candidates.py .
```

Do not delete files from heuristic output alone. Read the candidate files and evaluate the whole repository before deciding.

Delete process documentation such as release checklists, implementation summaries, dated audit snapshots, or phase reports that do not contain enduring product knowledge.

Preserve durable technical documentation and skills documentation, including:

- `README.md`
- `CHANGELOG.md`
- `MIGRATION.md`
- `ARCHITECTURE.md`
- `DESIGN.md`
- `API.md`
- `SKILL.md`
- package, module, CLI, platform, or deployment documentation that explains lasting behavior or usage

If a temporary document contains a few lasting technical details, move those details into the stable docs before deleting the temporary file.

See `references/doc-classification.md` for the decision rules.

### 3. Repair References and Broken Links

After deletions or doc moves, search the repository for stale references and repair them. Then run:

```bash
python scripts/check_markdown_links.py .
```

Use the output to fix broken relative links. Prefer redirecting references to stable docs rather than simply removing every link.

### 4. Analyze Changes and Choose the Release Tag

Find the previous reachable tag from the mirrored repository:

```bash
git tag --merged HEAD --sort=-v:refname | head -n 1
```

Review the diff from that tag to `HEAD`. For Go repositories, compare exported declarations:

```bash
python scripts/go_public_api_diff.py <previous-tag> --json
```

Judge the version bump from real public impact, not file count:

- `patch` for backward-compatible fixes only
- `minor` for meaningful new capabilities, significant public-surface changes in `0.x`, or breaking changes that should stay within the current major line by default
- `major` only when the user explicitly requests a major-version change

Compute the next tag after deciding the bump:

```bash
python scripts/next_tag.py --current <previous-tag> --bump <patch|minor|major>
```

See `references/versioning.md` for the rules and pre-1.0 handling.

If the change looks major-worthy under strict semantic versioning but the user did not request a major bump, keep the current major version, choose the most honest `minor` or `patch`, and call out the potential compatibility risk in the final summary.

### 5. Validate, Summarize, and Commit

Run the most obvious validation command for the repository. Examples:

- Go repositories: `go test ./...`
- Node repositories: the project test and lint commands if present

If validation surfaces lockfile or generated-file drift that belongs to the release, repair it before committing.

Write a Chinese release summary that covers:

- removed process documentation
- preserved or repaired technical documentation
- main code or behavior changes since the previous tag
- the previous tag and the new tag

Commit with a concise Chinese subject line that matches the release contents.

### 6. Tag and Push

Create or move an annotated tag for the chosen release version.

Push the branch first:

```bash
git push origin <target-branch>
```

Push the tag:

- new tag: `git push origin refs/tags/<tag>`
- existing tag that must move: `git push origin --force refs/tags/<tag>`

Force-updating the release tag is allowed when the user wants the current release line corrected after a follow-up commit.

### 7. Final Response

Report these items back to the user:

- source repository root
- temporary release directory
- target repository URL
- target branch
- previous tag
- new tag
- validation result
- commit hash
- push result, including whether the tag was force-updated

## Resources

### scripts/

- `prepare_release_workspace.py`: clone target repo into a temp workspace and mirror the source repo into it while preserving `.git`
- `find_process_doc_candidates.py`: first-pass heuristic finder for temporary process docs
- `check_markdown_links.py`: detect broken relative markdown links
- `go_public_api_diff.py`: compare exported Go declarations against a previous tag
- `next_tag.py`: compute the next semantic version from a chosen bump

### references/

- `workflow.md`: operating model and safety rules for the temporary clone workflow
- `doc-classification.md`: how to distinguish process docs from durable technical docs
- `versioning.md`: semantic-version guidance, including pre-1.0 handling and forced tag updates
