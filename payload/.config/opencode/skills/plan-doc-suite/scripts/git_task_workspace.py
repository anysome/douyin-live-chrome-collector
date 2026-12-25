#!/usr/bin/env python3
"""Manage task-scoped Git worktrees for parallel execution lanes."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

GitResult = subprocess.CompletedProcess[str]
BEIJING_TIMEZONE = ZoneInfo("Asia/Shanghai")


@dataclass(frozen=True)
class WorkspaceRequest:
    task: str
    branch_prefix: str
    base: str
    root: Path | None
    path: Path | None
    owner: str
    write_scopes: list[str]
    merge_gate: str
    delegation_mode: str
    ownership_map: Path | None


@dataclass(frozen=True)
class WorktreeInfo:
    path: Path
    branch: str | None
    head: str | None
    detached: bool


@dataclass(frozen=True)
class ListRow:
    task: str
    branch: str
    path: Path
    owner: str
    status: str
    source: str


def run_command(cmd: list[str], cwd: Path, check: bool = True) -> GitResult:
    return subprocess.run(
        cmd,
        cwd=cwd,
        check=check,
        text=True,
        capture_output=True,
    )


def git(repo_root: Path, *args: str, check: bool = True) -> GitResult:
    return run_command(["git", *args], cwd=repo_root, check=check)


def repo_root_for(path: Path) -> Path:
    target = path.parent if path.is_file() else path
    result = git(target, "rev-parse", "--show-toplevel")
    return Path(result.stdout.strip()).resolve()


def git_common_dir_for(repo_root: Path) -> Path:
    result = git(repo_root, "rev-parse", "--git-common-dir")
    common_dir = Path(result.stdout.strip())
    if common_dir.is_absolute():
        return common_dir.resolve()
    return (repo_root / common_dir).resolve()


def normalize_task_name(value: str) -> str:
    normalized = []
    previous_dash = False
    for char in value.strip().lower():
        if char.isalnum():
            normalized.append(char)
            previous_dash = False
            continue
        if not previous_dash:
            normalized.append("-")
            previous_dash = True
    task = "".join(normalized).strip("-")
    return task or "task"


def default_worktree_root(repo_root: Path) -> Path:
    return repo_root / ".worktree"


def manifest_path_for(repo_root: Path) -> Path:
    return git_common_dir_for(repo_root) / "plan-doc-suite" / "worktree-manifest.json"


def resolve_repo_relative_path(repo_root: Path, value: Path) -> Path:
    candidate = value if value.is_absolute() else repo_root / value
    return candidate.resolve()


def load_json_file(path: Path, default: dict[str, object]) -> dict[str, object]:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def save_json_file(path: Path, payload: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def beijing_now() -> str:
    return datetime.now(BEIJING_TIMEZONE).isoformat()


def load_manifest(repo_root: Path) -> dict[str, object]:
    return load_json_file(manifest_path_for(repo_root), {"version": 1, "entries": []})


def save_manifest(repo_root: Path, manifest: dict[str, object]) -> None:
    save_json_file(manifest_path_for(repo_root), manifest)


def load_ownership_map(ownership_map: Path) -> dict[str, object]:
    return load_json_file(
        ownership_map,
        {
            "version": 1,
            "kind": "plan-doc-suite-ownership-map",
            "entries": [],
        },
    )


def save_ownership_map(ownership_map: Path, payload: dict[str, object]) -> None:
    save_json_file(ownership_map, payload)


def build_branch_name(task: str, prefix: str) -> str:
    base = prefix.rstrip("/")
    suffix = normalize_task_name(task)
    return f"{base}/{suffix}" if base else suffix


def resolve_worktree_path(repo_root: Path, request: WorkspaceRequest) -> Path:
    if request.path is not None:
        return request.path.resolve()
    root = request.root.resolve() if request.root is not None else default_worktree_root(repo_root)
    return root / normalize_task_name(request.task)


def branch_exists(repo_root: Path, branch: str) -> bool:
    result = git(repo_root, "show-ref", "--verify", f"refs/heads/{branch}", check=False)
    return result.returncode == 0


def build_manifest_entry(
    request: WorkspaceRequest,
    branch: str,
    worktree_path: Path,
) -> dict[str, object]:
    created_at = beijing_now()
    return {
        "task": request.task,
        "branch": branch,
        "worktree_path": str(worktree_path.resolve()),
        "owner": request.owner,
        "write_scopes": request.write_scopes,
        "merge_gate": request.merge_gate,
        "delegation_mode": request.delegation_mode,
        "status": "active",
        "created_at": created_at,
        "updated_at": created_at,
        "removed_at": None,
    }


def build_ownership_entry(
    request: WorkspaceRequest,
    branch: str,
) -> dict[str, object]:
    created_at = beijing_now()
    return {
        "task": request.task,
        "branch": branch,
        "owner": request.owner,
        "write_scopes": request.write_scopes,
        "merge_gate": request.merge_gate,
        "delegation_mode": request.delegation_mode,
        "status": "active",
        "created_at": created_at,
        "updated_at": created_at,
        "removed_at": None,
        "last_checkpoint_commit": None,
        "runtime_worktree_path": None,
    }


def register_manifest_entry(repo_root: Path, entry: dict[str, object]) -> None:
    manifest = load_manifest(repo_root)
    entries = list(manifest.get("entries", []))
    worktree_path = entry["worktree_path"]
    retained = [item for item in entries if item.get("worktree_path") != worktree_path]
    retained.append(entry)
    manifest["entries"] = retained
    manifest["updated_at"] = beijing_now()
    save_manifest(repo_root, manifest)


def register_ownership_entry(ownership_map: Path, entry: dict[str, object]) -> None:
    payload = load_ownership_map(ownership_map)
    entries = list(payload.get("entries", []))
    task = entry["task"]
    retained = [item for item in entries if item.get("task") != task]
    retained.append(entry)
    payload["entries"] = retained
    payload["updated_at"] = beijing_now()
    save_ownership_map(ownership_map, payload)


def create_worktree(repo_root: Path, request: WorkspaceRequest) -> tuple[str, Path]:
    branch = build_branch_name(request.task, request.branch_prefix)
    path = resolve_worktree_path(repo_root, request)
    if path.exists():
        raise RuntimeError(f"worktree path already exists: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    if branch_exists(repo_root, branch):
        git(repo_root, "worktree", "add", str(path), branch)
        return branch, path
    git(repo_root, "worktree", "add", "-b", branch, str(path), request.base)
    return branch, path


def create_managed_worktree(repo_root: Path, request: WorkspaceRequest) -> tuple[str, Path]:
    branch, path = create_worktree(repo_root, request)
    register_manifest_entry(repo_root, build_manifest_entry(request, branch, path))
    if request.ownership_map is not None:
        ownership_entry = build_ownership_entry(request, branch)
        ownership_entry["runtime_worktree_path"] = str(path.resolve())
        register_ownership_entry(request.ownership_map, ownership_entry)
    return branch, path


def parse_worktree_list(output: str) -> list[WorktreeInfo]:
    entries: list[WorktreeInfo] = []
    record: dict[str, str | bool] = {}
    for line in output.splitlines() + [""]:
        if not line:
            if record:
                entries.append(
                    WorktreeInfo(
                        path=Path(str(record["worktree"])),
                        branch=str(record["branch"]).removeprefix("refs/heads/")
                        if "branch" in record
                        else None,
                        head=str(record["HEAD"]) if "HEAD" in record else None,
                        detached=bool(record.get("detached", False)),
                    )
                )
                record = {}
            continue
        key, _, value = line.partition(" ")
        record[key] = value if value else True
    return entries


def list_worktrees(repo_root: Path) -> list[WorktreeInfo]:
    result = git(repo_root, "worktree", "list", "--porcelain")
    return parse_worktree_list(result.stdout)


def manifest_entries(repo_root: Path) -> list[dict[str, object]]:
    return list(load_manifest(repo_root).get("entries", []))


def manifest_index(repo_root: Path) -> dict[str, dict[str, object]]:
    entries = manifest_entries(repo_root)
    return {
        str(Path(str(entry["worktree_path"])).resolve()): entry
        for entry in entries
    }


def resolve_remove_path(repo_root: Path, task: str | None, root: Path | None, path: Path | None) -> Path:
    if path is not None:
        return path.resolve()
    if not task:
        raise RuntimeError("remove requires --task or --path")
    request = WorkspaceRequest(
        task=task,
        branch_prefix="task",
        base="HEAD",
        root=root,
        path=None,
        owner="",
        write_scopes=[],
        merge_gate="",
        delegation_mode="",
        ownership_map=None,
    )
    return resolve_worktree_path(repo_root, request)


def branch_for_path(repo_root: Path, worktree_path: Path) -> str | None:
    for info in list_worktrees(repo_root):
        if info.path.resolve() == worktree_path.resolve():
            return info.branch
    return None


def retire_manifest_entry(repo_root: Path, worktree_path: Path) -> None:
    manifest = load_manifest(repo_root)
    updated = False
    entries = list(manifest.get("entries", []))
    for entry in entries:
        if Path(str(entry.get("worktree_path"))).resolve() != worktree_path.resolve():
            continue
        entry["status"] = "retired"
        entry["removed_at"] = beijing_now()
        entry["updated_at"] = entry["removed_at"]
        updated = True
    if updated:
        manifest["entries"] = entries
        manifest["updated_at"] = beijing_now()
        save_manifest(repo_root, manifest)


def retire_ownership_entry(ownership_map: Path, branch: str | None, worktree_path: Path) -> None:
    payload = load_ownership_map(ownership_map)
    updated = False
    entries = list(payload.get("entries", []))
    for entry in entries:
        same_branch = branch and entry.get("branch") == branch
        same_path = entry.get("runtime_worktree_path") == str(worktree_path.resolve())
        if not same_branch and not same_path:
            continue
        entry["status"] = "retired"
        entry["removed_at"] = beijing_now()
        entry["updated_at"] = entry["removed_at"]
        entry["runtime_worktree_path"] = None
        updated = True
    if updated:
        payload["entries"] = entries
        payload["updated_at"] = beijing_now()
        save_ownership_map(ownership_map, payload)


def remove_worktree(
    repo_root: Path,
    worktree_path: Path,
    force: bool,
    delete_branch: bool,
    ownership_map: Path | None = None,
) -> str | None:
    branch = branch_for_path(repo_root, worktree_path)
    args = ["worktree", "remove"]
    if force:
        args.append("--force")
    args.append(str(worktree_path))
    git(repo_root, *args)
    if delete_branch and branch:
        git(repo_root, "branch", "-D", branch)
    retire_manifest_entry(repo_root, worktree_path)
    if ownership_map is not None:
        retire_ownership_entry(ownership_map, branch, worktree_path)
    return branch


def build_list_rows(
    repo_root: Path,
    include_retired: bool,
    ownership_map: Path | None = None,
) -> list[ListRow]:
    active_paths = set()
    rows: list[ListRow] = []
    seen_keys: set[tuple[str, str]] = set()
    entries = manifest_index(repo_root)
    for info in list_worktrees(repo_root):
        resolved = str(info.path.resolve())
        active_paths.add(resolved)
        entry = entries.get(resolved, {})
        task = str(entry.get("task", "-"))
        branch = info.branch or "(detached)"
        rows.append(
            ListRow(
                task=task,
                branch=branch,
                path=info.path.resolve(),
                owner=str(entry.get("owner", "-")),
                status=str(entry.get("status", "untracked")),
                source="runtime",
            )
        )
        seen_keys.add((task, branch))
    if ownership_map is not None:
        payload = load_ownership_map(ownership_map)
        for entry in payload.get("entries", []):
            task = str(entry.get("task", "-"))
            branch = str(entry.get("branch", "-"))
            key = (task, branch)
            if key in seen_keys:
                continue
            status = str(entry.get("status", "active"))
            if status == "retired" and not include_retired:
                continue
            if status not in {"active", "retired"}:
                continue
            runtime_path = entry.get("runtime_worktree_path")
            rows.append(
                ListRow(
                    task=task,
                    branch=branch,
                    path=Path(str(runtime_path)).resolve()
                    if runtime_path
                    else ownership_map.resolve(),
                    owner=str(entry.get("owner", "-")),
                    status=status,
                    source="durable",
                )
            )
            seen_keys.add(key)
    if not include_retired:
        return rows
    for entry in manifest_entries(repo_root):
        path = Path(str(entry["worktree_path"])).resolve()
        if str(path) in active_paths:
            continue
        if entry.get("status") != "retired":
            continue
        key = (str(entry.get("task", "-")), str(entry.get("branch", "-")))
        if key in seen_keys:
            continue
        rows.append(
            ListRow(
                task=key[0],
                branch=key[1],
                path=path,
                owner=str(entry.get("owner", "-")),
                status="retired",
                source="runtime",
            )
        )
        seen_keys.add(key)
    return rows


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Manage task-scoped Git worktrees")
    parser.add_argument("--repo", default=".", help="Any path inside the target Git repository")
    subparsers = parser.add_subparsers(dest="command", required=True)
    add_create_parser(subparsers)
    add_list_parser(subparsers)
    add_remove_parser(subparsers)
    return parser


def add_create_parser(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    create = subparsers.add_parser("create", help="Create a task worktree")
    create.add_argument("--task", required=True, help="Task identifier such as MM-001")
    create.add_argument("--branch-prefix", default="task", help="Branch prefix such as task or lane")
    create.add_argument("--base", default="HEAD", help="Base ref for new branch creation")
    create.add_argument(
        "--root",
        type=Path,
        help="Root directory for deterministic worktree paths (defaults to ./.worktree inside the repo)",
    )
    create.add_argument("--path", type=Path, help="Explicit worktree path")
    create.add_argument("--owner", default="", help="Owner or agent responsible for the lane")
    create.add_argument("--write-scope", action="append", default=[], help="Writable scope such as src/api/**")
    create.add_argument("--merge-gate", default="", help="PR or integration gate required before merge")
    create.add_argument("--ownership-map", type=Path, help="Repository-relative or absolute path to the durable plan ownership map")
    create.add_argument("--delegation-mode", default="delegated", choices=["direct", "delegated", "parallel-agents"], help="Delegation strategy for this lane")


def add_list_parser(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    listing = subparsers.add_parser("list", help="List active worktrees")
    listing.add_argument("--all", action="store_true", help="Include retired manifest entries")
    listing.add_argument("--format", choices=["tsv", "table"], default="tsv", help="Output format for list rows")
    listing.add_argument("--header", action="store_true", help="Print a human-friendly TSV header row before the results")
    listing.add_argument("--ownership-map", type=Path, help="Repository-relative or absolute path to the durable plan ownership map")


def add_remove_parser(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    remove = subparsers.add_parser("remove", help="Remove a task worktree")
    remove.add_argument("--task", help="Task identifier used to derive the worktree path")
    remove.add_argument(
        "--root",
        type=Path,
        help="Root directory for deterministic worktree paths (defaults to ./.worktree inside the repo)",
    )
    remove.add_argument("--path", type=Path, help="Explicit worktree path")
    remove.add_argument("--force", action="store_true", help="Force worktree removal")
    remove.add_argument("--delete-branch", action="store_true", help="Delete the task branch after removal")
    remove.add_argument("--ownership-map", type=Path, help="Repository-relative or absolute path to the durable plan ownership map")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    return build_parser().parse_args(argv)


def create_from_args(repo_root: Path, args: argparse.Namespace) -> int:
    request = WorkspaceRequest(
        task=args.task,
        branch_prefix=args.branch_prefix,
        base=args.base,
        root=args.root,
        path=args.path,
        owner=args.owner,
        write_scopes=list(args.write_scope),
        merge_gate=args.merge_gate,
        delegation_mode=args.delegation_mode,
        ownership_map=resolve_repo_relative_path(repo_root, args.ownership_map)
        if args.ownership_map is not None
        else None,
    )
    branch, worktree_path = create_managed_worktree(repo_root, request)
    print(f"[OK] Created worktree: {worktree_path}")
    print(f"[OK] Branch: {branch}")
    print(f"[OK] Manifest: {manifest_path_for(repo_root)}")
    if request.ownership_map is not None: print(f"[OK] Ownership map: {request.ownership_map}")
    return 0


def row_cells(row: ListRow) -> list[str]:
    return [row.task, row.branch, str(row.path), row.owner, row.status, row.source]


def print_table_rows(rows: list[ListRow]) -> None:
    headers = ["task", "branch", "path", "owner", "status", "source"]
    body = [row_cells(row) for row in rows]
    widths = [len(title) for title in headers]
    for cells in body:
        widths = [max(width, len(cell)) for width, cell in zip(widths, cells)]

    def format_row(cells: list[str]) -> str:
        padded = [cell.ljust(width) for cell, width in zip(cells, widths)]
        return " | ".join(padded)

    print(format_row(headers))
    print("-+-".join("-" * width for width in widths))
    for cells in body:
        print(format_row(cells))


def list_from_args(
    repo_root: Path,
    include_retired: bool,
    ownership_map: Path | None,
    include_header: bool,
    output_format: str,
) -> int:
    rows = build_list_rows(repo_root, include_retired, ownership_map)
    if output_format == "table": print_table_rows(rows); return 0
    if include_header: print("task\tbranch\tpath\towner\tstatus\tsource")
    for row in rows:
        print("\t".join(row_cells(row)))
    return 0


def remove_from_args(repo_root: Path, args: argparse.Namespace) -> int:
    worktree_path = resolve_remove_path(repo_root, args.task, args.root, args.path)
    ownership_map = (
        resolve_repo_relative_path(repo_root, args.ownership_map)
        if args.ownership_map is not None
        else None
    )
    branch = remove_worktree(
        repo_root,
        worktree_path,
        args.force,
        args.delete_branch,
        ownership_map,
    )
    print(f"[OK] Removed worktree: {worktree_path}")
    if args.delete_branch and branch:
        print(f"[OK] Deleted branch: {branch}")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    repo_root = repo_root_for(Path(args.repo).resolve())
    try:
        if args.command == "create":
            return create_from_args(repo_root, args)
        if args.command == "list":
            ownership_map = (
                resolve_repo_relative_path(repo_root, args.ownership_map)
                if args.ownership_map is not None
                else None
            )
            return list_from_args(repo_root, args.all, ownership_map, args.header, args.format)
        return remove_from_args(repo_root, args)
    except RuntimeError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or str(exc)).strip()
        print(f"[ERROR] {detail}", file=sys.stderr)
        sys.exit(exc.returncode or 1)
