#!/usr/bin/env python3
"""Install the doc-pack validation workflow into a repository safely."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

DEFAULT_WORKFLOW_NAME = "doc-pack-validation.yml"
DEFAULT_TEMPLATE_NAME = "doc-pack-validation.github-workflow.yml"


def run_command(cmd: list[str], cwd: Path, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=cwd,
        check=check,
        text=True,
        capture_output=True,
    )


def git(repo_root: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return run_command(["git", *args], cwd=repo_root, check=check)


def repo_root_for(path: Path) -> Path:
    target = path.parent if path.is_file() else path
    result = git(target, "rev-parse", "--show-toplevel")
    return Path(result.stdout.strip()).resolve()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Install doc-pack validation workflow into .github/workflows safely"
    )
    parser.add_argument(
        "--repo",
        default=".",
        help="Any path inside the target Git repository (defaults to current directory)",
    )
    source_group = parser.add_mutually_exclusive_group(required=True)
    source_group.add_argument(
        "--task-dir",
        help="Task pack directory containing doc-pack-validation.github-workflow.yml",
    )
    source_group.add_argument(
        "--source",
        help="Explicit source workflow template file to install",
    )
    parser.add_argument(
        "--workflow-name",
        default=DEFAULT_WORKFLOW_NAME,
        help="Installed workflow filename under .github/workflows/",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite the target workflow file if it already exists",
    )
    return parser


def resolve_source(task_dir: str | None, source: str | None) -> Path:
    if task_dir is not None:
        return (Path(task_dir).resolve() / DEFAULT_TEMPLATE_NAME).resolve()
    if source is not None:
        return Path(source).resolve()
    raise ValueError("either --task-dir or --source is required")


def install_workflow(
    repo_root: Path,
    source: Path,
    workflow_name: str,
    force: bool,
) -> Path:
    if not source.exists() or not source.is_file():
        raise FileNotFoundError(f"source workflow template does not exist: {source}")

    target_dir = repo_root / ".github" / "workflows"
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / workflow_name

    if target.exists() and not force:
        raise FileExistsError(f"{target} already exists; use --force to overwrite")

    target.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
    return target


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        repo_root = repo_root_for(Path(args.repo).resolve())
        source = resolve_source(args.task_dir, args.source)
        target = install_workflow(repo_root, source, args.workflow_name, args.force)
    except (RuntimeError, ValueError, FileNotFoundError, FileExistsError, subprocess.CalledProcessError) as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    print(f"[OK] Installed workflow: {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
