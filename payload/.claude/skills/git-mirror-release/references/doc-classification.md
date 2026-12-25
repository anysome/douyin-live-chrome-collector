# Documentation Classification

The goal is to remove temporary process documentation while preserving durable technical knowledge.

Delete process documentation when the file is primarily about execution history instead of product knowledge. Common examples:

- Release checklists
- Implementation summaries
- Phase reports
- Audit snapshots tied to a specific date or campaign
- Temporary rollout notes
- "What we changed this round" recap files that duplicate commit history

Usually preserve stable documentation such as:

- `README.md`
- `CHANGELOG.md`
- `MIGRATION.md`
- `ARCHITECTURE.md`
- `DESIGN.md`
- `API.md`
- `SECURITY.md`
- `SKILL.md`
- Package, module, or platform documentation that explains behavior or usage

When classifying, use the whole repository as context:

- If a file documents an enduring subsystem, keep it even if the filename contains words like `design` or `report`.
- If a file mainly exists to narrate a one-time implementation effort, remove it even if it sits under `docs/`.
- If a temporary document contains a few durable details, move those details into stable docs before deleting the temporary file.

Signals that a file is probably process documentation:

- Date-stamped delivery notes
- Checklists and task completion markers
- Phase or milestone framing
- Discussion of who did what, how long it took, or what was executed this round
- Content that duplicates commit summaries rather than explaining the system

After deleting process docs:

1. Search for references to the removed files.
2. Redirect those references to stable documentation when possible.
3. Run the markdown link checker and repair any broken relative links.
