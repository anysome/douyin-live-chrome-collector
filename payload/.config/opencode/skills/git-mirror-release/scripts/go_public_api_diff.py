#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path


DECL_RE = re.compile(
    r"^(?:type [A-Z][A-Za-z0-9_]*\b|func(?: \([^)]*\))? [A-Z][A-Za-z0-9_]*\(|const [A-Z][A-Za-z0-9_]*\b|var [A-Z][A-Za-z0-9_]*\b)"
)


def run(cmd: list[str], cwd: Path | None = None) -> str:
    result = subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    return result.stdout


def should_scan(path: str) -> bool:
    return path.endswith(".go") and not path.endswith("_test.go") and "/vendor/" not in path


def collect_current(repo: Path) -> set[str]:
    signatures: set[str] = set()
    for path in repo.rglob("*.go"):
        rel = str(path.relative_to(repo))
        if not should_scan(rel):
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for line in text.splitlines():
            stripped = line.strip()
            if DECL_RE.match(stripped):
                signatures.add(stripped)
    return signatures


def collect_from_tag(repo: Path, tag: str) -> set[str]:
    signatures: set[str] = set()
    files = run(["git", "ls-tree", "-r", "--name-only", tag], cwd=repo).splitlines()
    for file_name in files:
        if not should_scan(file_name):
            continue
        text = run(["git", "show", f"{tag}:{file_name}"], cwd=repo)
        for line in text.splitlines():
            stripped = line.strip()
            if DECL_RE.match(stripped):
                signatures.add(stripped)
    return signatures


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Compare exported Go declarations between the current worktree and a git tag."
    )
    parser.add_argument("tag", help="previous tag to compare against")
    parser.add_argument("--repo", default=".", help="repository root")
    parser.add_argument("--json", action="store_true", help="emit JSON")
    args = parser.parse_args()

    repo = Path(args.repo).resolve()
    current = collect_current(repo)
    previous = collect_from_tag(repo, args.tag)

    result = {
        "tag": args.tag,
        "added": sorted(current - previous),
        "removed": sorted(previous - current),
    }

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print("---REMOVED---")
        for item in result["removed"]:
            print(item)
        print("---ADDED---")
        for item in result["added"]:
            print(item)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
