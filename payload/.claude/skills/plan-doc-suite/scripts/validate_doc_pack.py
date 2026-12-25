#!/usr/bin/env python3
"""Validate a planning doc pack for structural and release-gate consistency."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

ACCEPTED_PUSH_MARKERS = ("已 push", "已推送")
BLOCKED_PUSH_MARKER = "push blocked"
DEFERRED_PUSH_MARKER = "push deferred"
COMMIT_HASH_PATTERN = re.compile(r"\b[0-9a-f]{7,40}\b")
REVIEW_MODE_ENV = "PLAN_DOC_SUITE_REVIEW_MODE"
DEFAULT_REVIEW_MODE = "ai-agent"  # review by AI Agent (PM + Reviewer)
HUMAN_REVIEW_MODE = "human"       # override: requires explicit human signoff evidence
HUMAN_REVIEW_TOKENS = (
    "human reviewer", "human signoff", "reviewed by", "approved by",
    "signoff owner", "human approval", "人工审核", "人工复核",
    "人工批准", "人工签字", "真人审核", "真人复核",
    "真人批准", "签核", "审核人", "批准人",
)


@dataclass(frozen=True)
class PackPaths:
    blueprint: Path
    task_dir: Path
    ownership_map: Path
    schedule: Path
    cards: Path
    tasks: Path
    review_report: Path
    checklist: Path
    runbook: Path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Validate a plan-doc-suite pack for core structure and release-gate gaps")
    target_group = parser.add_mutually_exclusive_group(required=True)
    target_group.add_argument("--task-dir", action="append", help="Path to a generated <slug>_tasks directory; may be repeated")
    target_group.add_argument("--scan-root", help="Discover every <slug>_tasks directory under this root")
    parser.add_argument("--blueprint", help="Optional explicit path to the matching <slug>_blueprint.md file")
    parser.add_argument("--mode", choices=("draft", "wave-closeout", "release-ready"), default="draft", help="Validation strictness profile")
    return parser


def resolve_task_dir(value: str) -> Path:
    task_dir = Path(value).resolve()
    if not task_dir.exists() or not task_dir.is_dir():
        raise ValueError(f"task dir does not exist: {task_dir}")
    return task_dir


def discover_task_dirs(root: Path) -> list[Path]:
    if not root.exists() or not root.is_dir():
        raise ValueError(f"scan root does not exist: {root}")
    discovered = []
    for candidate in sorted(root.rglob("*_tasks")):
        if not candidate.is_dir():
            continue
        if (candidate / "ownership-map.json").exists():
            discovered.append(candidate.resolve())
    if not discovered:
        raise ValueError(f"no plan-doc-suite task dirs found under: {root}")
    return discovered


def infer_blueprint_path(task_dir: Path, override: str | None) -> Path:
    if override is not None:
        return Path(override).resolve()
    if not task_dir.name.endswith("_tasks"):
        raise ValueError("task dir must end with '_tasks' when --blueprint is not provided")
    slug = task_dir.name.removesuffix("_tasks")
    return (task_dir.parent / f"{slug}_blueprint.md").resolve()


def resolve_pack_paths(task_dir: Path, blueprint: Path) -> PackPaths:
    return PackPaths(
        blueprint=blueprint,
        task_dir=task_dir,
        ownership_map=task_dir / "ownership-map.json",
        schedule=task_dir / "SCHEDULE.md",
        cards=task_dir / "CARDS.md",
        tasks=task_dir / "TASKS.md",
        review_report=task_dir / "review-report.md",
        checklist=task_dir / "CHECKLIST.md",
        runbook=task_dir / "RUNBOOK.md",
    )


def read_text(path: Path) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")


def non_todo_lines(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if line.strip() and "[TODO" not in line]


def pack_docs(paths: PackPaths) -> list[Path]:
    return [
        paths.blueprint,
        paths.schedule,
        paths.cards,
        paths.tasks,
        paths.review_report,
        paths.checklist,
        paths.runbook,
    ]


def validate_core_files(paths: PackPaths) -> list[str]:
    findings: list[str] = []
    # v3 固定十件：CHECKLIST/RUNBOOK 恒在（无部署面时为 N/A + 依据形态），
    # progress/blocked-tasks 由 init 无条件生成——十件缺一即为结构不完整。
    required = [
        paths.blueprint,
        paths.ownership_map,
        paths.schedule,
        paths.cards,
        paths.tasks,
        paths.review_report,
        paths.task_dir / "progress.md",
        paths.task_dir / "blocked-tasks.md",
        paths.checklist,
        paths.runbook,
    ]
    for path in required:
        if not path.exists():
            findings.append(f"missing required file: {path}")
    return findings


# --------------- spec-level consistency validations ---------------

# 任务 ID 正则统一：与 task_progress.py 共用，≥2 字母前缀 + ≥1 数字编号。
# 双脚本分叉会导致收口档静默漏检（见 C1 修复），故抽到一处定义。
_TASK_ID_RE = re.compile(r"[A-Z]{2,}-\d+")
_WAVE_RE = re.compile(r"#+\s*Wave\s+(\d+)")
_REVIEW_PLACEHOLDER_PATTERNS = (
    re.compile(r"\[TODO:[^\]]+\]"),
    re.compile(r"\[\s*PASS\s*/\s*WARN\s*\]"),
    re.compile(r"\[\s*PASS\s*/\s*BLOCK\s*\]"),
    re.compile(r"\[\s*PASS\s*/\s*WARN\s*/\s*BLOCK\s*\]"),
    re.compile(
        r"\[\s*PASS\s*[—-][^\]]+\]\s*/\s*\[\s*WARN\s*[—-][^\]]+\]\s*/\s*\[\s*BLOCK\s*[—-][^\]]+\]"
    ),
)
_REVIEW_BLOCK_PATTERNS = (
    re.compile(r"\[\s*BLOCK(?:\s*[—-][^\]]+)?\s*\]"),
    re.compile(r"\*\*BLOCK\*\*"),
    re.compile(r"状态[：:]\s*`?\**BLOCK\**`?"),
)
_REVIEW_RESOLVED_TOKENS = ("已解决", "resolved")
# 通用占位标记：模板占位是填写规则不是内容，收口档残留一律拦截（review-report 另有专项检查）。
_GENERIC_PLACEHOLDER_MARKERS = ("[TODO", "[必填")
# 蓝图推测标记：ai-inferred 内容的行内前缀，须在蓝图定稿呈批（Phase 0.5）批准后清除。
_INFERRED_MARKER = "〔推测〕"


def _body_indicates_done(body: str) -> bool:
    """判断任务卡正文是否标记为 DONE，容错多种形态（修 M10）。

    覆盖：`状态：\`DONE\``（全角冒号+反引号）、`状态: \`DONE\``（半角冒号）、
    `状态：DONE`（无反引号）、表格行 `| \`DONE\` |` / `| DONE |` 等。
    """
    if "DONE" not in body:
        return False
    return bool(re.search(r"状态\s*[:：]\s*`?DONE`?", body)
                or re.search(r"\|\s*`?DONE`?\s*\|", body))


def _extract_ids(text: str) -> set[str]:
    return set(_TASK_ID_RE.findall(text))


def validate_tasks_cards_consistency(paths: PackPaths) -> list[str]:
    findings: list[str] = []
    tids_tasks = _extract_ids(read_text(paths.tasks))
    tids_cards = _extract_ids(read_text(paths.cards))
    if not tids_tasks and not tids_cards:
        return []
    if not tids_tasks:
        findings.append("TASKS.md: 未检测到任务 ID（可能仍为 [TODO] 状态）")
    if not tids_cards:
        findings.append("CARDS.md: 未检测到任务 ID（可能仍为 [TODO] 状态）")
    missing = tids_tasks - tids_cards
    extra = tids_cards - tids_tasks
    if missing:
        findings.append(f"TASKS.md → CARDS.md 缺失: {', '.join(sorted(missing))}")
    if extra:
        findings.append(f"CARDS.md → TASKS.md 缺失: {', '.join(sorted(extra))}")
    return findings


def validate_wave_schedule_consistency(paths: PackPaths) -> list[str]:
    findings: list[str] = []
    waves_tasks = set(_WAVE_RE.findall(read_text(paths.tasks)))
    waves_sched = set(_WAVE_RE.findall(read_text(paths.schedule)))
    if not waves_tasks:
        return []
    missing = waves_tasks - waves_sched
    if missing:
        findings.append(f"TASKS.md Wave {sorted(missing)} 在 SCHEDULE.md 无对应")
    return findings


def validate_done_evidence(paths: PackPaths) -> list[str]:
    """收口档校验：DONE 卡必须有真实验证证据——一个可查的 commit hash。

    M9 强化：旧实现只要 body 出现「证据」二字或含糊 `commit` 字样即放行，
    "审计留痕：见证据" 这类空话也能过。现在要求匹配到真实 7-40 位 hex commit hash
    （或显式的 `push blocked <hash>` 留痕），杜绝话术式伪证据。
    """
    findings: list[str] = []
    cards = read_text(paths.cards)
    sections = re.split(r"###\s+([A-Z]{2,}-\d+)", cards)
    for i in range(1, len(sections), 2):
        tid = sections[i]
        body = sections[i + 1] if i + 1 < len(sections) else ""
        if not _body_indicates_done(body):
            continue
        # 要求真实 commit hash：`commit <7-40hex>` 或独立出现的 hex 串
        has_commit_hash = re.search(r"\bcommit\s+[0-9a-f]{7,40}\b", body, re.IGNORECASE) \
            or re.search(r"\b[0-9a-f]{7,40}\b", body)
        if not has_commit_hash:
            findings.append(f"{tid}: DONE 但缺少真实验证证据（需可查的 commit hash，不接受『见证据』类话术）")
    return findings


def validate_done_acceptance_cmd(paths: PackPaths) -> list[str]:
    """收口档校验：DONE 卡必须声明可执行『验收命令』（非 TODO 占位）。

    全自动模式下，缺可执行验收命令等于没有机器可校验的完成口径，
    容易演变成 AI 自评放水。故在 wave-closeout/release-ready 收紧。
    """
    findings: list[str] = []
    cards = read_text(paths.cards)
    sections = re.split(r"###\s+([A-Z]{2,}-\d+)", cards)
    for i in range(1, len(sections), 2):
        tid = sections[i]
        body = sections[i + 1] if i + 1 < len(sections) else ""
        if _body_indicates_done(body):
            m = re.search(r"-\s*验收命令\s*[：:]\s*(.+)", body)
            declared = m.group(1).strip() if m else ""
            if not declared or "[TODO" in declared:
                findings.append(f"{tid}: DONE 但未声明可执行『验收命令』（仍为 TODO 或缺失）")
    return findings


def validate_traceability(paths: PackPaths) -> list[str]:
    """收口档校验：TASKS.md 必须含非占位的『追溯矩阵』，锚定成功指标→任务。

    多波次自动推进时，追溯矩阵是把执行拉回预设目标的回溯锚点。
    """
    findings: list[str] = []
    text = read_text(paths.tasks)
    if not text:
        return findings
    if "追溯矩阵" not in text:
        findings.append("TASKS.md: 缺少『追溯矩阵』，无法回溯成功指标→任务的覆盖")
        return findings
    # 抽取追溯矩阵段落，确认存在非 TODO 的数据行
    section = text.split("追溯矩阵", 1)[1]
    section = re.split(r"\n##\s", section, 1)[0]
    data_rows = [
        line for line in section.splitlines()
        if line.strip().startswith("|")
        and "[TODO" not in line
        and "成功指标" not in line
        and not re.match(r"^\|[\s\-|]+\|$", line.strip())
    ]
    if not data_rows:
        findings.append("TASKS.md: 『追溯矩阵』仍为空或全是 TODO 占位，需填入成功指标→任务映射")
    return findings


def _review_report_lines(text: str) -> list[tuple[int, str]]:
    lines: list[tuple[int, str]] = []
    for lineno, raw_line in enumerate(text.splitlines(), start=1):
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("<!--"):
            continue
        lines.append((lineno, stripped))
    return lines


def _is_review_placeholder_line(line: str) -> bool:
    return any(pattern.search(line) for pattern in _REVIEW_PLACEHOLDER_PATTERNS)


def _is_review_block_line(line: str) -> bool:
    if _is_review_placeholder_line(line):
        return False
    return any(pattern.search(line) for pattern in _REVIEW_BLOCK_PATTERNS)


def _line_marked_resolved(line: str) -> bool:
    lowered = line.lower()
    return any(token in line or token in lowered for token in _REVIEW_RESOLVED_TOKENS)


def validate_review_placeholders_cleared(paths: PackPaths) -> list[str]:
    findings: list[str] = []
    placeholders = [
        f"L{lineno}: {line}"
        for lineno, line in _review_report_lines(read_text(paths.review_report))
        if _is_review_placeholder_line(line)
    ]
    if placeholders:
        preview = "; ".join(placeholders[:3])
        if len(placeholders) > 3:
            preview += " ..."
        findings.append(
            "review-report.md 仍含模板占位（需在 Phase 2.5 完成 AI 初审填写）: "
            + preview
        )
    return findings


def validate_review_block_resolved(paths: PackPaths) -> list[str]:
    findings: list[str] = []
    review_text = read_text(paths.review_report)
    if not review_text:
        return findings
    unresolved = [
        f"L{lineno}: {line}"
        for lineno, line in _review_report_lines(review_text)
        if _is_review_block_line(line) and not _line_marked_resolved(line)
    ]
    if unresolved:
        preview = "; ".join(unresolved[:3])
        if len(unresolved) > 3:
            preview += " ..."
        findings.append("review-report.md 存在 BLOCK 级问题未标记已解决: " + preview)
    return findings


def validate_release_ready_ownership_map(paths: PackPaths) -> list[str]:
    findings: list[str] = []
    text = read_text(paths.ownership_map)
    if not text:
        return findings
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        return ["ownership-map.json 不是合法 JSON，无法检查 pending checkpoint 状态"]

    pending = sorted(
        str(entry.get("task") or "<unknown>")
        for entry in payload.get("entries", [])
        if entry.get("last_checkpoint_commit") == "pending"
    )
    if pending:
        findings.append(
            "ownership-map.json 存在未 finalize 的 checkpoint: "
            + ", ".join(pending)
            + "。请执行 wave closeout 并传入 --ownership-map，使用 task dir 下的 "
            + "evidence/runtime-pending-checkpoints.json 回填真实 SHA。"
        )
    return findings


def review_mode_from_env(env: dict[str, str] | None = None) -> str:
    """Return current review mode: 'ai-agent' (default) or 'human' (explicit signoff required)."""
    active_env = os.environ if env is None else env
    value = active_env.get(REVIEW_MODE_ENV, DEFAULT_REVIEW_MODE).strip().lower()
    if value == HUMAN_REVIEW_MODE:
        return HUMAN_REVIEW_MODE
    return DEFAULT_REVIEW_MODE


def human_review_docs(paths: PackPaths, mode: str) -> list[Path]:
    docs = [paths.cards]
    if mode in {"wave-closeout", "release-ready"} and paths.checklist.exists():
        docs.append(paths.checklist)
    if mode == "release-ready" and paths.runbook.exists():
        docs.append(paths.runbook)
    return docs


def line_has_human_review_evidence(line: str) -> bool:
    lowered = line.lower()
    return any(token in lowered for token in HUMAN_REVIEW_TOKENS)


def validate_human_review_signoff(paths: PackPaths, mode: str) -> list[str]:
    findings: list[str] = []
    if review_mode_from_env() != HUMAN_REVIEW_MODE:
        return findings
    for path in human_review_docs(paths, mode):
        lines = non_todo_lines(read_text(path))
        if any(line_has_human_review_evidence(line) for line in lines):
            continue
        findings.append(f"{path.name}: {REVIEW_MODE_ENV}=human requires explicit human reviewer / signoff evidence")
    return findings


def relevant_remote_sync_lines(text: str) -> list[str]:
    lines: list[str] = []
    for line in non_todo_lines(text):
        lowered = line.lower()
        if "push" in lowered or "远程同步" in line or "推送" in line or "波次收口" in line:
            lines.append(line)
    return lines


def accepted_remote_sync_docs(paths: PackPaths, mode: str) -> list[Path]:
    docs = [paths.schedule]
    if mode in {"wave-closeout", "release-ready"} and paths.checklist.exists():
        docs.append(paths.checklist)
    if mode == "release-ready" and paths.runbook.exists():
        docs.append(paths.runbook)
    return docs


def evaluate_remote_sync_line(path_name: str, line: str) -> tuple[bool, bool, str | None]:
    lowered = line.lower()
    if DEFERRED_PUSH_MARKER in lowered:
        return (False, False, f"{path_name}: remote sync is still deferred; wave closeout and release gates require a final decision")
    if BLOCKED_PUSH_MARKER in lowered:
        if COMMIT_HASH_PATTERN.search(line) is None:
            return (False, False, f"{path_name}: 'push blocked' must include a local commit hash")
        return (True, True, None)
    if any(marker in line for marker in ACCEPTED_PUSH_MARKERS):
        return (True, False, None)
    return (False, False, None)


def validate_remote_sync(path: Path) -> list[str]:
    findings: list[str] = []
    lines = relevant_remote_sync_lines(read_text(path))
    if not lines:
        return [f"{path.name}: missing explicit remote sync decision; record '已 push' or 'push blocked' with a local commit hash"]
    accepted = False
    for line in lines:
        accepted_here, finalized_here, finding = evaluate_remote_sync_line(path.name, line)
        if finding is not None:
            findings.append(finding)
        if accepted_here:
            accepted = True
    if not accepted:
        findings.append(f"{path.name}: remote sync decision is not finalized; need '已 push' or 'push blocked' with a local commit hash")
    return findings


def validate_placeholders_cleared(paths: PackPaths) -> list[str]:
    """收口档全 pack 占位残留扫描（review-report.md 另有专项检查，此处跳过）。

    模板占位（[TODO / [必填）给出的是填写规则而非内容；收口时残留说明
    访谈未完成或填写偷懒。draft 档不查——骨架期允许占位存在。
    """
    findings: list[str] = []
    for path in pack_docs(paths):
        if path == paths.review_report:
            continue
        text = read_text(path)
        if not text:
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            for marker in _GENERIC_PLACEHOLDER_MARKERS:
                if marker in line:
                    findings.append(
                        f"{path.name}:{lineno} 残留模板占位 `{marker}`——访谈/填写未完成不得收口"
                    )
                    break
    return findings


def validate_blueprint_inferred_cleared(paths: PackPaths) -> list[str]:
    """收口档蓝图推测标记扫描：〔推测〕必须在定稿呈批后清零。

    残留意味着 AI 推测未经用户批准（Phase 0.5 呈批 gate 被跳过或呈批不完整）。
    """
    findings: list[str] = []
    for lineno, line in enumerate(read_text(paths.blueprint).splitlines(), 1):
        if _INFERRED_MARKER in line:
            findings.append(
                f"{paths.blueprint.name}:{lineno} 残留未转正推测标记 {_INFERRED_MARKER}——"
                "AI 推测须在蓝图定稿 gate 逐条呈批，批准后删除标记"
            )
    return findings


def validate_na_entries_have_basis(paths: PackPaths) -> list[str]:
    """收口档 N/A 依据扫描：CHECKLIST/RUNBOOK 的 N/A 条目必须带「依据」。

    「无部署面」是一个被记录的判断而非静默省略——N/A 不带依据无法复盘判断来源。
    """
    findings: list[str] = []
    for path in (paths.checklist, paths.runbook):
        for lineno, line in enumerate(read_text(path).splitlines(), 1):
            if "N/A" in line and "依据" not in line:
                findings.append(
                    f"{path.name}:{lineno} N/A 条目缺少依据——须写成 `N/A — 依据：<访谈结论>`"
                )
    return findings


def validate_pack(paths: PackPaths, mode: str) -> list[str]:
    findings = []
    findings.extend(validate_core_files(paths))
    findings.extend(validate_tasks_cards_consistency(paths))
    findings.extend(validate_wave_schedule_consistency(paths))
    if mode in {"wave-closeout", "release-ready"}:
        findings.extend(validate_done_evidence(paths))
        findings.extend(validate_done_acceptance_cmd(paths))
        findings.extend(validate_traceability(paths))
        findings.extend(validate_review_placeholders_cleared(paths))
        findings.extend(validate_review_block_resolved(paths))
        findings.extend(validate_placeholders_cleared(paths))
        findings.extend(validate_blueprint_inferred_cleared(paths))
        findings.extend(validate_na_entries_have_basis(paths))
    if mode == "release-ready":
        findings.extend(validate_release_ready_ownership_map(paths))
    findings.extend(validate_human_review_signoff(paths, mode))
    if mode in {"wave-closeout", "release-ready"}:
        for path in accepted_remote_sync_docs(paths, mode):
            findings.extend(validate_remote_sync(path))
    return findings


def collect_skip_verify_warnings(paths: PackPaths, mode: str) -> list[str]:
    """收口档亮灯：列出所有跳过验收实跑（--skip-verify）的 DONE 任务。

    这是 WARN 而非 BLOCK——按「规范内给最大自动执行权限」的原则，
    skip-verify 已强制留痕，收口时亮灯提示供事后复盘，但不拦截收口。
    优先读 progress.md 证据栏的 [SKIP-VERIFY] 戳；无则回落读 skip-verify-ledger.json。
    """
    if mode not in {"wave-closeout", "release-ready"}:
        return []
    warnings: list[str] = []
    progress_text = read_text(paths.task_dir / "progress.md")
    for line in progress_text.splitlines():
        if "[SKIP-VERIFY]" in line and line.strip().startswith("|"):
            cols = [c.strip() for c in line.strip("|").split("|")]
            tid = cols[0] if cols else "?"
            warnings.append(f"{tid}: DONE 但跳过了验收实跑（[SKIP-VERIFY]），请复盘 evidence/skip-verify-ledger.json")
    if warnings:
        return warnings
    # 回落：progress.md 无戳时读 durable ledger
    ledger = paths.task_dir / "evidence" / "skip-verify-ledger.json"
    if ledger.exists():
        try:
            payload = json.loads(ledger.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return warnings
        for entry in payload.get("entries", []):
            tid = entry.get("task", "?")
            reason = entry.get("reason", "")
            warnings.append(f"{tid}: 跳过验收实跑（ledger 记录）— 原因: {reason}")
    return warnings


def validate_task_dir(task_dir: Path, blueprint_override: str | None, mode: str) -> tuple[list[str], list[str]]:
    """返回 (findings, warnings)：findings 拦收口（exit=1），warnings 只亮灯不拦。"""
    blueprint = infer_blueprint_path(task_dir, blueprint_override)
    paths = resolve_pack_paths(task_dir, blueprint)
    findings = validate_pack(paths, mode)
    warnings = collect_skip_verify_warnings(paths, mode)
    return findings, warnings


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.task_dir:
            task_dirs = [resolve_task_dir(item) for item in args.task_dir]
        else:
            task_dirs = discover_task_dirs(Path(args.scan_root).resolve())
    except ValueError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    failed = 0
    warned = 0
    for task_dir in task_dirs:
        try:
            findings, warnings = validate_task_dir(task_dir, args.blueprint, args.mode)
        except ValueError as exc:
            print(f"[ERROR] Validation failed for {task_dir} ({args.mode})")
            print(f" - {exc}")
            failed += 1
            continue

        if findings:
            print(f"[ERROR] Validation failed for {task_dir} ({args.mode})")
            for finding in findings:
                print(f" - {finding}")
            failed += 1
            # 即使已判失败，skip-verify 亮灯照常打印，供复盘
            for warning in warnings:
                print(f" [WARN] {warning}")
            continue

        if warnings:
            warned += 1
            print(f"[OK] Validation passed for {task_dir} ({args.mode})，但有 skip-verify 亮灯项：")
            for warning in warnings:
                print(f" [WARN] {warning}")
        else:
            print(f"[OK] Validation passed for {task_dir} ({args.mode})")

    print(f"[OK] Validation summary: checked={len(task_dirs)} passed={len(task_dirs) - failed} failed={failed} warned={warned}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
