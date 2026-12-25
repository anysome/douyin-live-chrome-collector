#!/usr/bin/env python3
"""Inventory differences between an upstream directory and a local overlay directory."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path


def file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(65536)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def collect_files(root: Path) -> dict[str, Path]:
    files: dict[str, Path] = {}
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(root).as_posix()
        if rel.startswith(".git/"):
            continue
        files[rel] = path
    return files


def build_inventory(upstream: Path, local: Path) -> dict:
    upstream_files = collect_files(upstream)
    local_files = collect_files(local)

    upstream_only = sorted(set(upstream_files) - set(local_files))
    local_only = sorted(set(local_files) - set(upstream_files))
    common = sorted(set(upstream_files) & set(local_files))

    common_same: list[str] = []
    common_diff: list[str] = []
    for rel in common:
        if file_hash(upstream_files[rel]) == file_hash(local_files[rel]):
            common_same.append(rel)
        else:
            common_diff.append(rel)

    return {
        "upstream_root": str(upstream),
        "local_root": str(local),
        "counts": {
            "upstream_only": len(upstream_only),
            "local_only": len(local_only),
            "common_same": len(common_same),
            "common_diff": len(common_diff),
        },
        "upstream_only": upstream_only,
        "local_only": local_only,
        "common_same": common_same,
        "common_diff": common_diff,
    }


def build_report(payload: dict, limit: int) -> str:
    def block(title: str, items: list[str], hint: str) -> list[str]:
        lines = [f"{title}: {len(items)}", hint]
        for item in items[:limit]:
            lines.append(f"- {item}")
        if len(items) > limit:
            lines.append(f"- ... 其余 {len(items) - limit} 个")
        lines.append("")
        return lines

    lines = [
        "=" * 60,
        "Overlay Sync Inventory",
        "=" * 60,
        "",
        f"upstream: {payload['upstream_root']}",
        f"local: {payload['local_root']}",
        "",
    ]
    lines.extend(block("upstream_only", payload["upstream_only"], "默认候选：评估是否引入"))
    lines.extend(block("local_only", payload["local_only"], "默认动作：保留本地"))
    lines.extend(block("common_diff", payload["common_diff"], "默认动作：逐文件判断是否属于正向优化"))
    lines.extend(block("common_same", payload["common_same"], "无需动作"))
    return "\n".join(lines).rstrip()


def resolve_existing_dir(raw_path: str, label: str) -> Path:
    resolved = Path(raw_path).expanduser().resolve()
    if not resolved.is_dir():
        raise SystemExit(f"{label} 目录不存在: {resolved}")
    return resolved


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare upstream and local directories for overlay sync")
    parser.add_argument("--upstream", required=True, help="Upstream directory")
    parser.add_argument("--local", required=True, help="Local directory")
    parser.add_argument("--limit", type=int, default=20, help="Max entries per section")
    parser.add_argument("--json", action="store_true")
    cli = parser.parse_args()

    upstream = resolve_existing_dir(cli.upstream, "upstream")
    local = resolve_existing_dir(cli.local, "local")

    payload = build_inventory(upstream, local)

    if cli.json:
        json.dump(payload, sys.stdout, ensure_ascii=False, indent=2)
        sys.stdout.write("\n")
        return

    print(build_report(payload, cli.limit))


if __name__ == "__main__":
    main()
