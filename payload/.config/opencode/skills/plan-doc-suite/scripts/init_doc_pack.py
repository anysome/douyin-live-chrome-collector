#!/usr/bin/env python3
"""Scaffold a planning doc pack from bundled templates."""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

try:
    from .init_doc_pack_profiles import (
        DEFAULT_LANE_PROFILE,
        DEFAULT_PRESET,
        extract_lane_policy_defaults,
        lane_profile_defaults,
    )
except ImportError:
    from init_doc_pack_profiles import (  # type: ignore
        DEFAULT_LANE_PROFILE,
        DEFAULT_PRESET,
        extract_lane_policy_defaults,
        lane_profile_defaults,
    )

DEFAULT_MANIFEST_REF = "./ownership-map.json"
DEFAULT_OWNERSHIP_MAP_NAME = "ownership-map.json"
RUNTIME_MANIFEST_REF = ".git/plan-doc-suite/worktree-manifest.json"


def normalize_slug(value: str) -> str:
    value = value.strip().lower()
    value = re.sub(r"[^a-z0-9]+", "-", value)
    value = re.sub(r"-{2,}", "-", value).strip("-")
    return value or "plan-doc-pack"


def infer_prefix(slug: str) -> str:
    """从 slug 推导任务前缀，保证结果恒为 ≥2 个大写字母。

    下游 CARDS/TASKS/progress 与两个脚本的任务 ID 正则统一要求前缀 ≥2 字母
    （见 core-spec §3）；单段短 slug（如 `x`）若只产出 1 字母，会让 validate
    的一致性检查静默漏检，故此处兜底补齐到 2 位。
    """
    parts = [part for part in slug.split("-") if part]
    letters = "".join(part[0].upper() for part in parts[:4])
    if len(letters) < 2:
        # 单段短 slug（首字母组不足 2 位）：改用 slug 自身的字母数字
        letters = re.sub(r"[^A-Za-z0-9]", "", slug).upper()
    if len(letters) < 2:
        # 仍不足 2 位（如 slug 只有 1 个字符）：固定补齐，杜绝单字母前缀
        letters = (letters + "PLN")[:3]
    return letters[:4]


def read_template(base: Path, name: str) -> str:
    return (base / "assets" / "templates" / name).read_text(encoding="utf-8")


def runtime_evidence_root_ref(task_dir: Path, workspace_root: Path | None = None) -> str:
    evidence_dir = (task_dir / "evidence").resolve()
    base_root = (workspace_root or Path.cwd()).resolve()
    try:
        return evidence_dir.relative_to(base_root).as_posix() + "/"
    except ValueError:
        return "./evidence/"


def cli_option_present(argv: list[str], option: str) -> bool:
    prefix = f"{option}="
    return any(token == option or token.startswith(prefix) for token in argv)


def render(
    template: str,
    context: "RenderContext",
    extra_replacements: dict[str, str] | None = None,
) -> str:
    rendered = template
    from datetime import datetime as _dt
    replacements = {
        "TITLE": context.title,
        "SLUG": context.slug,
        "PREFIX": context.prefix,
        "MANIFEST_REF": context.manifest_ref,
        "RUNTIME_MANIFEST_REF": RUNTIME_MANIFEST_REF,
        "PRESET": context.preset,
        "LANE_PROFILE": context.lane_profile,
        "DEFAULT_RUNTIME_EVIDENCE_ROOT": context.default_runtime_evidence_root,
        "DATE": _dt.now().strftime("%m-%d %H:%M"),
    }
    if extra_replacements:
        replacements.update(extra_replacements)
    for key, value in replacements.items():
        rendered = rendered.replace(f"{{{{{key}}}}}", value)
    return rendered


def write_file(path: Path, content: str, force: bool) -> None:
    if path.exists() and not force:
        raise FileExistsError(f"{path} already exists; use --force to overwrite")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


@dataclass(frozen=True)
class PackPaths:
    blueprint: Path
    task_dir: Path
    ownership_map: Path
    schedule: Path
    cards: Path
    tasks: Path
    checklist: Path
    runbook: Path
    task_companion_template: Path
    review_report: Path
    progress: Path
    blocked_tasks: Path


@dataclass(frozen=True)
class RenderContext:
    skill_dir: Path
    title: str
    slug: str
    prefix: str
    manifest_ref: str
    preset: str
    lane_profile: str
    default_runtime_evidence_root: str
    force: bool


@dataclass(frozen=True)
class ScaffoldOptions:
    include_release: bool
    include_task_companion_template: bool


def resolve_pack_paths(out_root: Path, slug: str) -> PackPaths:
    task_dir = out_root / f"{slug}_tasks"
    return PackPaths(
        blueprint=out_root / f"{slug}_blueprint.md",
        task_dir=task_dir,
        ownership_map=task_dir / DEFAULT_OWNERSHIP_MAP_NAME,
        schedule=task_dir / "SCHEDULE.md",
        cards=task_dir / "CARDS.md",
        tasks=task_dir / "TASKS.md",
        checklist=task_dir / "CHECKLIST.md",
        runbook=task_dir / "RUNBOOK.md",
        task_companion_template=task_dir / "TASK_COMPANION_TEMPLATE.md",
        review_report=task_dir / "review-report.md",
        progress=task_dir / "progress.md",
        blocked_tasks=task_dir / "blocked-tasks.md",
    )


def write_core_pack(context: RenderContext, paths: PackPaths) -> None:
    write_file(paths.blueprint, render(read_template(context.skill_dir, "blueprint.md.tpl"), context), context.force)
    write_file(paths.ownership_map, render(read_template(context.skill_dir, "ownership-map.json.tpl"), context), context.force)
    write_file(paths.schedule, render(read_template(context.skill_dir, "schedule.md.tpl"), context), context.force)
    write_file(paths.cards, render(read_template(context.skill_dir, "cards.md.tpl"), context), context.force)
    write_file(paths.tasks, render(read_template(context.skill_dir, "tasks.md.tpl"), context), context.force)


def write_progress_pack(context: RenderContext, paths: PackPaths) -> None:
    """始终生成的进度追踪三件套."""
    for tpl_name, path in [
        ("review-report.md.tpl", paths.review_report),
        ("progress.md.tpl", paths.progress),
        ("blocked-tasks.md.tpl", paths.blocked_tasks),
    ]:
        write_file(path, render(read_template(context.skill_dir, tpl_name), context), context.force)


def write_release_pack(context: RenderContext, paths: PackPaths) -> None:
    write_file(paths.checklist, render(read_template(context.skill_dir, "checklist.md.tpl"), context), context.force)
    write_file(paths.runbook, render(read_template(context.skill_dir, "runbook.md.tpl"), context), context.force)


def write_task_companion_template(context: RenderContext, paths: PackPaths) -> None:
    write_file(paths.task_companion_template, render(read_template(context.skill_dir, "task-companion.md.tpl"), context), context.force)


def print_summary(paths: PackPaths, context: RenderContext, options: ScaffoldOptions) -> None:
    print(f"[OK] Created blueprint: {paths.blueprint}")
    print(f"[OK] Created task pack: {paths.task_dir}")
    print(f"[OK] Created ownership map: {paths.ownership_map}")
    print(f"[OK] Created review report: {paths.review_report}")
    print(f"[OK] Created progress tracker: {paths.progress}")
    print(f"[OK] Created blocked tasks log: {paths.blocked_tasks}")
    print(f"[OK] Prefix: {context.prefix}")
    print(f"[OK] Preset: {context.preset}")
    if options.include_release:
        print(f"[OK] Created release docs: {paths.checklist}, {paths.runbook}")
    if options.include_task_companion_template:
        print(f"[OK] Created task companion template: {paths.task_companion_template}")


def build_render_context(args: argparse.Namespace, raw_argv: list[str], skill_dir: Path) -> tuple[PackPaths, RenderContext, ScaffoldOptions]:
    out_root = Path(args.out).resolve()
    slug = normalize_slug(args.slug or args.title)
    prefix = (args.prefix or infer_prefix(slug)).upper()
    preset = args.preset
    lane_profile_explicit = cli_option_present(raw_argv, "--lane-profile")
    lane_profile = args.lane_profile if lane_profile_explicit else DEFAULT_LANE_PROFILE

    # v3: 产出固定十件——CHECKLIST/RUNBOOK 无条件生成（无部署面时以 N/A + 依据形态填写）。
    # 旧 flag 保留以兼容既有调用，但不再影响文件集合。
    include_release = True
    if cli_option_present(raw_argv, "--without-release-docs"):
        print("[WARN] v3 起产出固定十件，--without-release-docs 不再生效：CHECKLIST.md/RUNBOOK.md 仍会生成")

    paths = resolve_pack_paths(out_root, slug)
    context = RenderContext(
        skill_dir=skill_dir,
        title=args.title,
        slug=slug,
        prefix=prefix,
        manifest_ref=args.manifest_ref,
        preset=preset,
        lane_profile=lane_profile,
        default_runtime_evidence_root=runtime_evidence_root_ref(paths.task_dir, Path.cwd().resolve()),
        force=args.force,
    )
    options = ScaffoldOptions(
        include_release=include_release,
        include_task_companion_template=args.with_task_companion_template,
    )
    return paths, context, options


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Initialize a planning doc pack")
    parser.add_argument("title", help="User-facing pack title")
    parser.add_argument("--slug", help="File stem in lowercase hyphen-case")
    parser.add_argument("--prefix", help="Task prefix such as MM or RT")
    parser.add_argument("--out", default="docs/plans", help="Output root directory")
    parser.add_argument("--manifest-ref", default=DEFAULT_MANIFEST_REF, help="Ownership-map reference to embed in generated docs")
    parser.add_argument("--preset", choices=("lean-team", "release", "manual"), default=DEFAULT_PRESET, help="High-level generator shortcut")
    parser.add_argument("--lane-profile", choices=("lean-team", "custom"), help="Team shape for lane defaults")
    parser.add_argument("--with-release-docs", action="store_true", help="Deprecated: CHECKLIST.md/RUNBOOK.md are always generated (v3 fixed ten-file pack)")
    parser.add_argument("--without-release-docs", action="store_true", help="Deprecated: no effect since v3 (pack is fixed at ten files)")
    parser.add_argument("--with-task-companion-template", action="store_true", help="Also create TASK_COMPANION_TEMPLATE.md")
    parser.add_argument("--force", action="store_true", help="Overwrite existing files")
    return parser


def main(argv: list[str] | None = None) -> int:
    raw_argv = list(argv or sys.argv[1:])
    args = build_parser().parse_args(raw_argv)
    skill_dir = Path(__file__).resolve().parent.parent
    paths, context, options = build_render_context(args, raw_argv, skill_dir)

    try:
        write_core_pack(context, paths)
        write_progress_pack(context, paths)
        if options.include_release:
            write_release_pack(context, paths)
        if options.include_task_companion_template:
            write_task_companion_template(context, paths)
    except FileExistsError as exc:
        print(f"[ERROR] {exc}")
        return 1

    print_summary(paths, context, options)
    return 0


if __name__ == "__main__":
    sys.exit(main())
