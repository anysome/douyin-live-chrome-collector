#!/usr/bin/env python3
"""Preflight checks for fork upstream synchronization."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


@dataclass
class GitResult:
    ok: bool
    stdout: str = ""
    stderr: str = ""


def run_git(repo: Path, *args: str) -> GitResult:
    proc = subprocess.run(
        ["git", *args],
        cwd=repo,
        text=True,
        capture_output=True,
        check=False,
    )
    return GitResult(proc.returncode == 0, proc.stdout.strip(), proc.stderr.strip())


def require_git_repo(repo: Path) -> None:
    result = run_git(repo, "rev-parse", "--show-toplevel")
    if not result.ok:
        raise SystemExit(f"不是 Git 仓库: {repo}")


def get_remotes(repo: Path) -> dict[str, str]:
    result = run_git(repo, "remote", "-v")
    remotes: dict[str, str] = {}
    if not result.ok:
        return remotes
    for line in result.stdout.splitlines():
        parts = line.split()
        if len(parts) >= 3 and parts[2] == "(fetch)" and parts[0] not in remotes:
            remotes[parts[0]] = parts[1]
    return remotes


def list_local_branches(repo: Path) -> list[str]:
    result = run_git(repo, "for-each-ref", "--format=%(refname:short)", "refs/heads")
    return [line.strip() for line in result.stdout.splitlines() if line.strip()] if result.ok else []


def list_remote_branches(repo: Path, remote: str) -> list[str]:
    result = run_git(
        repo,
        "for-each-ref",
        "--format=%(refname:short)",
        f"refs/remotes/{remote}",
    )
    if not result.ok:
        return []
    branches: list[str] = []
    prefix = f"{remote}/"
    for line in result.stdout.splitlines():
        line = line.strip()
        if line and line != f"{remote}/HEAD" and line.startswith(prefix):
            branches.append(line[len(prefix) :])
    return branches


def detect_remote_head(repo: Path, remote: str) -> str | None:
    result = run_git(repo, "symbolic-ref", "--short", f"refs/remotes/{remote}/HEAD")
    if not result.ok or not result.stdout:
        return None
    return result.stdout.split("/", 1)[1] if "/" in result.stdout else result.stdout


def detect_current_branch(repo: Path) -> str | None:
    result = run_git(repo, "rev-parse", "--abbrev-ref", "HEAD")
    if not result.ok or result.stdout == "HEAD":
        return None
    return result.stdout


def is_dirty(repo: Path) -> bool:
    result = run_git(repo, "status", "--porcelain")
    return bool(result.stdout) if result.ok else False


def pick_default(candidates: list[str], preferred: tuple[str, ...]) -> str | None:
    for name in preferred:
        if name in candidates:
            return name
    return candidates[0] if candidates else None


def detect_target_branch(
    requested: str,
    current_branch: str | None,
    local_branches: list[str],
    origin_head: str | None,
) -> str | None:
    if requested != "auto":
        return requested
    if current_branch:
        return current_branch
    if origin_head:
        return origin_head
    return pick_default(local_branches, ("main", "master"))


def detect_upstream_branch(
    requested: str,
    upstream_head: str | None,
    upstream_branches: list[str],
) -> str | None:
    if requested != "auto":
        return requested
    if upstream_head:
        return upstream_head
    return pick_default(upstream_branches, ("main", "master"))


def build_actions(remotes: dict[str, str], config: dict[str, str | None]) -> list[str]:
    actions: list[str] = []
    upstream_remote = str(config["upstream_remote"])
    upstream_url = config["upstream_url"]
    target_branch = config["target_branch"]
    upstream_branch = config["upstream_branch"]

    if upstream_remote not in remotes and upstream_url:
        actions.append(f"git remote add {upstream_remote} {upstream_url}")
    elif upstream_remote not in remotes:
        actions.append(f"缺少远程 {upstream_remote}，需要提供 upstream_url 或先手动添加")

    actions.append("git fetch origin --tags")
    actions.append(f"git fetch {upstream_remote} --tags")

    if target_branch:
        actions.append(f"git checkout {target_branch}")
        actions.append(f"git pull --ff-only origin {target_branch}")
        sync_branch = f"sync/upstream-{datetime.now().strftime('%Y%m%d')}"
        actions.append(f"git checkout -b {sync_branch}")
        if upstream_branch:
            actions.append(f"git merge {upstream_remote}/{upstream_branch}")
    else:
        actions.append("无法自动识别 target_branch，需显式指定")

    return actions


def parse_cli() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Preflight checks for fork upstream sync")
    parser.add_argument("--repo", default=".", help="Git repository path")
    parser.add_argument("--upstream-url", help="Upstream repository URL")
    parser.add_argument("--upstream-remote", default="upstream")
    parser.add_argument("--origin-remote", default="origin")
    parser.add_argument("--target-branch", default="auto")
    parser.add_argument("--upstream-branch", default="auto")
    parser.add_argument("--dirty-policy", default="abort", choices=["abort", "stash", "commit-required"])
    parser.add_argument("--json", action="store_true")
    return parser.parse_args()


def resolve_repo_path(raw_path: str) -> Path:
    repo = Path(raw_path).expanduser().resolve()
    require_git_repo(repo)
    return repo


def collect_notes(state: dict) -> list[str]:
    notes: list[str] = []
    if state["dirty"]:
        if state["dirty_policy"] == "abort":
            notes.append("工作区不干净；默认策略应先停止并整理改动")
        elif state["dirty_policy"] == "stash":
            notes.append("工作区不干净；可先 stash，再执行同步")
        else:
            notes.append("工作区不干净；应先整理为提交再继续")

    if state["upstream_remote"] in state["remotes"] and not state["upstream_branches"]:
        notes.append(f"远程 {state['upstream_remote']} 已存在，但未发现本地已 fetch 的远程分支")
    if not state["target_branch"]:
        notes.append("无法自动识别目标分支，请显式传入 --target-branch")
    if not state["upstream_branch"]:
        notes.append("无法自动识别上游分支，请显式传入 --upstream-branch")
    return notes


def build_payload(cli: argparse.Namespace) -> dict:
    repo = resolve_repo_path(cli.repo)
    remotes = get_remotes(repo)
    local_branches = list_local_branches(repo)
    current_branch = detect_current_branch(repo)
    dirty = is_dirty(repo)
    origin_head = detect_remote_head(repo, cli.origin_remote) if cli.origin_remote in remotes else None
    upstream_head = detect_remote_head(repo, cli.upstream_remote) if cli.upstream_remote in remotes else None
    upstream_branches = list_remote_branches(repo, cli.upstream_remote) if cli.upstream_remote in remotes else []

    target_branch = detect_target_branch(cli.target_branch, current_branch, local_branches, origin_head)
    upstream_branch = detect_upstream_branch(cli.upstream_branch, upstream_head, upstream_branches)
    action_config = {
        "upstream_remote": cli.upstream_remote,
        "upstream_url": cli.upstream_url,
        "target_branch": target_branch,
        "upstream_branch": upstream_branch,
    }
    note_state = {
        "dirty": dirty,
        "dirty_policy": cli.dirty_policy,
        "upstream_remote": cli.upstream_remote,
        "remotes": remotes,
        "upstream_branches": upstream_branches,
        "target_branch": target_branch,
        "upstream_branch": upstream_branch,
    }

    return {
        "repo_path": str(repo),
        "origin_remote": cli.origin_remote,
        "upstream_remote": cli.upstream_remote,
        "remotes": remotes,
        "current_branch": current_branch,
        "dirty_worktree": dirty,
        "local_branches": local_branches,
        "origin_head": origin_head,
        "upstream_head": upstream_head,
        "upstream_remote_branches": upstream_branches,
        "target_branch": target_branch,
        "upstream_branch": upstream_branch,
        "recommended_actions": build_actions(remotes, action_config),
        "notes": collect_notes(note_state),
    }


def build_report(payload: dict) -> str:
    lines = [
        "=" * 60,
        "Fork Upstream Sync 预检",
        "=" * 60,
        "",
        f"仓库路径: {payload['repo_path']}",
        f"当前分支: {payload['current_branch'] or '[detached HEAD]'}",
        f"工作区状态: {'dirty' if payload['dirty_worktree'] else 'clean'}",
        f"origin: {payload['remotes'].get(payload['origin_remote'], '[missing]')}",
        f"{payload['upstream_remote']}: {payload['remotes'].get(payload['upstream_remote'], '[missing]')}",
        f"target branch: {payload['target_branch'] or '[unknown]'}",
        f"upstream branch: {payload['upstream_branch'] or '[unknown]'}",
        "",
        "推荐动作:",
    ]
    for action in payload["recommended_actions"]:
        lines.append(f"- {action}")
    if payload["notes"]:
        lines.extend(["", "注意事项:"])
        for note in payload["notes"]:
            lines.append(f"- {note}")
    return "\n".join(lines)


def main() -> None:
    cli = parse_cli()
    payload = build_payload(cli)

    if cli.json:
        json.dump(payload, sys.stdout, ensure_ascii=False, indent=2)
        sys.stdout.write("\n")
        return

    print(build_report(payload))


if __name__ == "__main__":
    main()
