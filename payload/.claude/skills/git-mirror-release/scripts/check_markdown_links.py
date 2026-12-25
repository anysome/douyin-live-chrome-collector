#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


LINK_RE = re.compile(r"!\[[^\]]*\]\(([^)]+)\)|\[[^\]]*\]\(([^)]+)\)")
CODE_FENCE_RE = re.compile(r"^```")


def iter_markdown_files(root: Path) -> list[Path]:
    results: list[Path] = []
    for path in root.rglob("*.md"):
        if any(part in {".git", "node_modules"} for part in path.parts):
            continue
        results.append(path)
    return sorted(results)


def strip_code_fences(text: str) -> list[str]:
    lines: list[str] = []
    in_fence = False
    for line in text.splitlines():
        if CODE_FENCE_RE.match(line.strip()):
            in_fence = not in_fence
            continue
        if not in_fence:
            lines.append(line)
    return lines


def should_skip_target(target: str) -> bool:
    if not target:
        return True
    return (
        target.startswith("http://")
        or target.startswith("https://")
        or target.startswith("mailto:")
        or target.startswith("#")
    )


def check_links(root: Path) -> list[dict[str, str | int]]:
    broken: list[dict[str, str | int]] = []
    for md_file in iter_markdown_files(root):
        lines = strip_code_fences(md_file.read_text(encoding="utf-8"))
        for line_number, line in enumerate(lines, start=1):
            for match in LINK_RE.finditer(line):
                raw_target = (match.group(1) or match.group(2) or "").strip()
                if should_skip_target(raw_target):
                    continue
                target = raw_target.split("#", 1)[0].strip()
                if not target:
                    continue
                resolved = (md_file.parent / target).resolve()
                if not resolved.exists():
                    broken.append(
                        {
                            "file": str(md_file),
                            "line": line_number,
                            "target": raw_target,
                        }
                    )
    return broken


def main() -> int:
    parser = argparse.ArgumentParser(description="Check relative markdown links under a repository root.")
    parser.add_argument("root", nargs="?", default=".", help="repository root to scan")
    parser.add_argument("--json", action="store_true", help="emit JSON")
    args = parser.parse_args()

    broken = check_links(Path(args.root).resolve())
    if args.json:
        print(json.dumps(broken, ensure_ascii=False, indent=2))
    else:
        for item in broken:
            print(f"{item['file']}:{item['line']}:{item['target']}")
    return 1 if broken else 0


if __name__ == "__main__":
    raise SystemExit(main())
