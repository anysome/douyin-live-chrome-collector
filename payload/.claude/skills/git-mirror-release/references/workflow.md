# Workflow Notes

This skill publishes through a temporary clone rather than pushing from the source repository directly.

Use this order:

1. Prepare a clean temporary release workspace with `scripts/prepare_release_workspace.py`.
2. Analyze the mirrored repository inside the temporary clone, not the source repository.
3. Remove only process documents that are temporary delivery artifacts.
4. Repair broken references after deletions or path changes.
5. Compare against the latest reachable tag, validate, commit, tag, and push.

Why this matters:

- The temporary clone keeps the real remote identity, refs, and tag history.
- The source repository can stay dirty or contain unrelated git state without polluting the release push.
- All release decisions should be made against the mirrored workspace that will actually be committed.

Default assumptions:

- Source repository: current git repository root unless the user explicitly supplies a different source path.
- Target branch: the remote default branch unless the user explicitly provides a branch.
- Push behavior: push the target branch, then create or force-update the release tag if needed.

Safety rules:

- Never delete a document only because its filename looks procedural. Read the file and assess repo context first.
- Never rewrite module paths or package import paths only because the GitHub organization casing changed. Respect the module declaration in code.
- If the mirrored workspace contains unrelated uncommitted changes after copy, stop and inspect before committing.
