#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


FILENAME_PATTERNS = {
    re.compile(r"implementation", re.I): "filename contains implementation",
    re.compile(r"summary", re.I): "filename contains summary",
    re.compile(r"checklist", re.I): "filename contains checklist",
    re.compile(r"audit", re.I): "filename contains audit",
    re.compile(r"phase", re.I): "filename contains phase",
    re.compile(r"plan", re.I): "filename contains plan",
    re.compile(r"report", re.I): "filename contains report",
    re.compile(r"release", re.I): "filename contains release",
    re.compile(r"实施|总结|清单|阶段|审计|计划|复盘|发布"): "filename contains process wording",
}

CONTENT_PATTERNS = {
    re.compile(r"生成时间|执行时长|工作流|发布计划|回滚预案"): "content looks like execution or release notes",
    re.compile(r"CI Gate|Phase [0-9]+|Known Issues", re.I): "content looks phase or gate oriented",
    re.compile(r"本轮已确认|阶段性|工作流程|实施完成总结"): "content describes a phase summary",
}

STABLE_NAME_HINTS = {
    "readme",
    "changelog",
    "contributing",
    "security",
    "license",
    "migration",
    "architecture",
    "design",
    "api",
    "skill",
}


def iter_markdown_files(root: Path) -> list[Path]:
    results: list[Path] = []
    for path in root.rglob("*.md"):
        if any(part in {".git", "node_modules"} for part in path.parts):
            continue
        results.append(path)
    return sorted(results)


def score_file(path: Path) -> dict[str, object] | None:
    relative = str(path)
    lowered_name = path.stem.lower()
    lowered_path = relative.lower()
    text = path.read_text(encoding="utf-8", errors="ignore")[:12000]

    score = 0
    reasons: list[str] = []

    for pattern, reason in FILENAME_PATTERNS.items():
        if pattern.search(lowered_path):
            score += 3
            reasons.append(reason)

    for pattern, reason in CONTENT_PATTERNS.items():
        if pattern.search(text):
            score += 2
            reasons.append(reason)

    if any(token in lowered_path for token in ("docs/skills/", "/references/", "/agents/")):
        score -= 3
        reasons.append("path suggests skill or reference documentation")

    if lowered_name in STABLE_NAME_HINTS:
        score -= 2
        reasons.append("stable documentation basename")

    if score < 3:
        return None

    return {
        "path": relative,
        "score": score,
        "reasons": reasons,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Find markdown files that look like process or phase documentation."
    )
    parser.add_argument("root", nargs="?", default=".", help="repository root to scan")
    parser.add_argument("--json", action="store_true", help="emit JSON")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    candidates = [item for path in iter_markdown_files(root) if (item := score_file(path))]
    candidates.sort(key=lambda item: (-int(item["score"]), str(item["path"])))

    if args.json:
        print(json.dumps(candidates, ensure_ascii=False, indent=2))
    else:
        for item in candidates:
            reasons = "; ".join(item["reasons"])
            print(f"{item['score']:02d} {item['path']} :: {reasons}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
