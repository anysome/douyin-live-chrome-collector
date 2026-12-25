# Versioning Guidance

Use semantic versioning, but judge the bump from real public impact rather than file count.

Default release policy for this skill:

- Always emit a three-part version such as `v1.2.3`.
- Unless the user explicitly requests otherwise, do not proactively bump the first version number.
- The model may choose the second or third version number on its own based on the observed change impact.
- If a change looks major-worthy under strict semantic versioning, keep the current major version by default and mention the compatibility risk in the release summary.

Core rules:

- `patch`: backward-compatible fixes only
- `minor`: new capabilities, meaningful behavior expansion, or major-like changes that still need to remain under the current major line by default
- `major`: reserved for cases where the user explicitly wants to change the first version number

Pre-1.0 rule:

- For `0.x.y`, prefer `minor` when the public surface changes significantly, including breaking changes.
- Use `patch` only for narrow fixes that do not materially expand or reshape the public contract.

Release analysis checklist:

1. Find the latest reachable tag from the mirrored branch.
2. Review diffs from that tag to `HEAD`.
3. For Go repositories, compare exported declarations with `scripts/go_public_api_diff.py`.
4. Also inspect behavior changes that may not appear in declarations:
   - lifecycle changes
   - CLI flag or command changes
   - configuration semantics
   - protocol, auth, routing, logging, or output behavior
5. Choose the smallest honest bump while keeping the current major version unless the user asked otherwise.

Tag handling:

- If the intended tag does not exist, create an annotated tag.
- If the intended tag already exists but must move because of a release-fix commit, force-update the tag locally and push it with `git push origin --force refs/tags/<tag>`.
- Report clearly when a tag was force-moved.
