#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def run(
    cmd: list[str],
    cwd: Path | None = None,
    capture: bool = True,
    strip: bool = True,
) -> str:
    result = subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        check=True,
        text=True,
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.PIPE if capture else None,
    )
    if not capture:
        return ""
    return result.stdout.strip() if strip else result.stdout


def infer_repo_name(target: str) -> str:
    cleaned = target.rstrip("/").rsplit("/", 1)[-1]
    if cleaned.endswith(".git"):
        cleaned = cleaned[:-4]
    return cleaned or "repo"


def discover_source_root(source_arg: str | None) -> Path:
    probe = Path(source_arg).resolve() if source_arg else Path.cwd()
    try:
        root = run(["git", "rev-parse", "--show-toplevel"], cwd=probe)
    except subprocess.CalledProcessError as exc:
        where = source_arg or str(probe)
        raise SystemExit(f"failed to resolve source git repo from {where}: {exc.stderr.strip()}") from exc
    return Path(root)


def resolve_default_branch(repo: Path) -> str:
    try:
        remote_head = run(
            ["git", "symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD"],
            cwd=repo,
        )
        if remote_head.startswith("origin/"):
            return remote_head.split("/", 1)[1]
    except subprocess.CalledProcessError:
        pass
    return run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=repo)


def branch_exists(repo: Path, ref: str) -> bool:
    result = subprocess.run(
        ["git", "show-ref", "--verify", "--quiet", ref],
        cwd=str(repo),
        text=True,
    )
    return result.returncode == 0


def checkout_branch(repo: Path, branch: str) -> None:
    current = run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=repo)
    if current == branch:
        return
    if branch_exists(repo, f"refs/heads/{branch}"):
        run(["git", "checkout", branch], cwd=repo, capture=False)
        return
    if branch_exists(repo, f"refs/remotes/origin/{branch}"):
        run(["git", "checkout", "-B", branch, f"origin/{branch}"], cwd=repo, capture=False)
        return
    run(["git", "checkout", "-B", branch], cwd=repo, capture=False)


def clear_worktree(repo: Path) -> None:
    for entry in repo.iterdir():
        if entry.name == ".git":
            continue
        if entry.is_symlink() or entry.is_file():
            entry.unlink()
        else:
            shutil.rmtree(entry)


def iter_source_entries(source_root: Path) -> list[Path]:
    output = run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=source_root,
        strip=False,
    )
    if not output:
        return []
    return [Path(item) for item in output.split("\0") if item]


def copy_source_tree(source_root: Path, target_root: Path) -> None:
    for rel_path in iter_source_entries(source_root):
        entry = source_root / rel_path
        destination = target_root / rel_path
        destination.parent.mkdir(parents=True, exist_ok=True)
        if entry.is_symlink():
            destination.symlink_to(entry.readlink())
            continue
        if entry.is_dir():
            shutil.copytree(
                entry,
                destination,
                symlinks=True,
                copy_function=shutil.copy2,
                ignore=shutil.ignore_patterns(".git"),
            )
            continue
        shutil.copy2(entry, destination)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Clone a target git repository into a temporary directory, keep only .git, "
            "then copy the current source repository into the temporary clone."
        )
    )
    parser.add_argument("target", help="target repository URL or cloneable path")
    parser.add_argument(
        "--source",
        help="source repository path; defaults to the current git repository root",
    )
    parser.add_argument(
        "--branch",
        help="target branch to use; defaults to the remote default branch",
    )
    parser.add_argument(
        "--temp-root",
        help="directory under which the temporary clone is created",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="emit JSON instead of human-readable text",
    )
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    source_root = discover_source_root(args.source)
    repo_name = infer_repo_name(args.target)
    temp_dir = Path(
        tempfile.mkdtemp(
            prefix=f"git-mirror-release-{repo_name}-",
            dir=args.temp_root or None,
        )
    )

    run(["git", "clone", args.target, str(temp_dir)], capture=False)

    default_branch = resolve_default_branch(temp_dir)
    target_branch = args.branch or default_branch
    checkout_branch(temp_dir, target_branch)
    clear_worktree(temp_dir)
    copy_source_tree(source_root, temp_dir)

    result = {
        "source_root": str(source_root),
        "target": args.target,
        "temp_dir": str(temp_dir),
        "default_branch": default_branch,
        "target_branch": target_branch,
    }

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        for key, value in result.items():
            print(f"{key}={value}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
