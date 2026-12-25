#!/usr/bin/env python3
"""Task progress tracking with DAG-based dependency resolution.

This module provides:
- Progress/blocked task persistence (progress.md / blocked-tasks.md)
- DAG dependency resolution from CARDS.md or TASKS.md
- Topological sort → execute in correct order
- next-ready: list tasks whose deps are all satisfied
- propagate: cascade BLOCKED status to downstream tasks
- Scope validation for sub-agent contract enforcement
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

BEIJING_TIMEZONE = ZoneInfo("Asia/Shanghai")
TASK_STATUSES = ("TODO", "IN_PROGRESS", "DONE", "BLOCKED")


# --------------- data types ---------------

@dataclass
class Attempt:
    """Single recovery attempt for a blocked task."""
    strategy: str
    result: str
    timestamp: str = field(default_factory=lambda: datetime.now(BEIJING_TIMEZONE).strftime("%m-%d %H:%M"))


@dataclass
class TaskEntry:
    task_id: str
    wave: str
    status: str = "TODO"
    attempts: int = 0
    owner: str = "-"
    evidence: str = "-"
    last_update: str = field(default_factory=lambda: datetime.now(BEIJING_TIMEZONE).strftime("%m-%d %H:%M"))


@dataclass
class BlockedTask:
    task_id: str
    task_name: str
    blocked_time: str
    level: str = "中"
    affected: str = ""
    attempts: list[Attempt] = field(default_factory=list)
    unblock_conditions: list[str] = field(default_factory=list)
    owner: str = "AI"


@dataclass
class Progress:
    title: str
    tasks: list[TaskEntry] = field(default_factory=list)
    blocked: list[BlockedTask] = field(default_factory=list)


# --------------- progress.md parsing ---------------

# 任务 ID 正则统一：与 validate_doc_pack.py 共用 [A-Z]{2,}-\d+（≥2 字母 + ≥1 数字）。
# 单字母 prefix（如 slug='x'→'X'）会让两脚本各认各的、收口档静默漏检（C1）。
_TASK_ID = r"[A-Z]{2,}-\d+"
_TABLE_ROW = re.compile(
    rf"^\|\s*({_TASK_ID})\s*\|\s*(TODO|IN_PROGRESS|DONE|BLOCKED)\s*\|\s*(\d+)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|"
)
_BLOCKED_TASK_HEADER = re.compile(rf"^##\s+({_TASK_ID}):\s*(.+)")
_WAVE_HEADER = re.compile(r"^##\s+Wave\s+\d+:\s*(.+)")


def parse_progress(task_dir: Path) -> Progress:
    """Parse progress.md into structured data."""
    path = task_dir / "progress.md"
    if not path.exists():
        raise FileNotFoundError(f"progress.md not found in {task_dir}")
    text = path.read_text(encoding="utf-8")
    title = _extract_title(text)

    entries: list[TaskEntry] = []
    current_wave = ""
    for line in text.splitlines():
        wave_match = _WAVE_HEADER.match(line)
        if wave_match:
            current_wave = wave_match.group(1).strip()
            continue
        row_match = _TABLE_ROW.match(line.strip())
        if row_match:
            entries.append(TaskEntry(
                task_id=row_match.group(1),
                wave=current_wave,
                status=row_match.group(2),
                attempts=int(row_match.group(3)),
                owner=row_match.group(4).strip() or "-",
                evidence=row_match.group(5).strip() or "-",
            ))

    return Progress(title=title, tasks=entries)


def parse_blocked_tasks(task_dir: Path) -> list[BlockedTask]:
    """Parse blocked-tasks.md for recovery context."""
    path = task_dir / "blocked-tasks.md"
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8")
    blocked: list[BlockedTask] = []
    current: BlockedTask | None = None

    for line in text.splitlines():
        header_match = _BLOCKED_TASK_HEADER.match(line.strip())
        if header_match:
            if current is not None:
                blocked.append(current)
            current = BlockedTask(
                task_id=header_match.group(1),
                task_name=header_match.group(2).strip(),
                blocked_time=datetime.now(BEIJING_TIMEZONE).strftime("%Y-%m-%d %H:%M CST"),
            )
            continue
        if current is None:
            continue
        stripped = line.strip()
        if stripped.startswith("- **阻塞时间**:"):
            time_str = stripped.removeprefix("- **阻塞时间**:").strip()
            current.blocked_time = time_str
        elif stripped.startswith("- **阻塞级别**:"):
            current.level = stripped.removeprefix("- **阻塞级别**:").strip()
        elif stripped.startswith("- **影响**:"):
            current.affected = stripped.removeprefix("- **影响**:").strip()
        elif stripped.startswith("- **负责人**:") and current.owner == "AI":
            current.owner = stripped.removeprefix("- **负责人**:").strip()
        elif stripped.startswith("| ") and "|" in stripped[2:] and any(kw in stripped.lower() for kw in ["策略", "strategy"]):
            continue
        elif stripped.startswith("| ") and "|" in stripped[2:]:
            cols = [c.strip() for c in stripped.strip("|").split("|")]
            if len(cols) >= 4:
                strategy = cols[1] if len(cols) > 1 else ""
                result = cols[2] if len(cols) > 2 else ""
                timestamp = cols[3] if len(cols) > 3 else ""
                current.attempts.append(Attempt(strategy=strategy, result=result, timestamp=timestamp))
        elif stripped == "- [ ]" or stripped.startswith("- [ ] "):
            cond = stripped.removeprefix("- [ ] ").strip()
            current.unblock_conditions.append(cond)

    if current is not None:
        blocked.append(current)
    return blocked


def _extract_title(text: str) -> str:
    for line in text.splitlines():
        if line.startswith("# "):
            return line.removeprefix("# 进度追踪 — ").strip()
    return "Unknown"


# --------------- writing ---------------

def _cell(value: str) -> str:
    """把要写进 markdown 表格单元格的文本做安全转义。

    C5 防线：evidence / owner 可能含 `|`（如 mark-done 拼的
    `[SKIP-VERIFY] ... | 跳过原因: ... | 人工签核: boss`）。裸 `|` 会撑破
    表格列结构，round-trip 解析时 evidence 被截断，合规留痕（签核/跳过原因）
    静默丢失。此处把半角 `|` 转全角 `｜`，保列结构、留全文；换行也压平。
    """
    return str(value).replace("|", "｜").replace("\n", " ").replace("\r", " ")


def save_progress(progress: Progress, task_dir: Path) -> None:
    """Write progress.md from Progress dataclass."""
    done = sum(1 for t in progress.tasks if t.status == "DONE")
    blocked = sum(1 for t in progress.tasks if t.status == "BLOCKED")
    total = len(progress.tasks)
    now = datetime.now(BEIJING_TIMEZONE).strftime("%m-%d %H:%M")

    lines = [
        f"# 进度追踪 — {progress.title}",
        f"> 更新于: {now} CST | 整体: {done}/{total} 完成 ({blocked} 阻塞)",
        "",
    ]

    waves: dict[str, list[TaskEntry]] = {}
    for task in progress.tasks:
        waves.setdefault(task.wave, []).append(task)

    wave_idx = 0
    for wave_name, wave_tasks in waves.items():
        wave_idx += 1
        w_done = sum(1 for t in wave_tasks if t.status == "DONE")
        w_blocked = sum(1 for t in wave_tasks if t.status == "BLOCKED")
        w_in_progress = sum(1 for t in wave_tasks if t.status == "IN_PROGRESS")
        w_todo = sum(1 for t in wave_tasks if t.status == "TODO")
        lines.append(f"## Wave {wave_idx}: {wave_name}")
        lines.append(f"> 统计: {len(wave_tasks)} 任务 | {w_done} 完成 | {w_in_progress} 进行中 | {w_blocked} 阻塞 | {w_todo} 待开始")
        lines.append("")
        lines.append("| 任务 | 状态 | 尝试 | 负责人 | 证据 |")
        lines.append("|------|------|------|--------|------|")
        for task in wave_tasks:
            lines.append(f"| {task.task_id} | {task.status} | {task.attempts} | {_cell(task.owner)} | {_cell(task.evidence)} |")
        lines.append("")

    lines.append("## 统计")
    lines.append("| Wave | 总计 | 完成 | 进行中 | 阻塞 | 待开始 |")
    lines.append("|------|------|------|--------|------|--------|")
    for wave_name, wave_tasks in waves.items():
        w_done = sum(1 for t in wave_tasks if t.status == "DONE")
        w_blocked = sum(1 for t in wave_tasks if t.status == "BLOCKED")
        w_in_progress = sum(1 for t in wave_tasks if t.status == "IN_PROGRESS")
        w_todo = sum(1 for t in wave_tasks if t.status == "TODO")
        lines.append(f"| {wave_name} | {len(wave_tasks)} | {w_done} | {w_in_progress} | {w_blocked} | {w_todo} |")

    (task_dir / "progress.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def save_blocked_tasks(blocked: list[BlockedTask], task_dir: Path) -> None:
    """Write blocked-tasks.md from BlockedTask list."""
    lines = ["# 阻塞任务记录", ""]
    for bt in blocked:
        lines.extend([
            f"## {bt.task_id}: {bt.task_name}",
            "",
            f"- **阻塞时间**: {bt.blocked_time}",
            f"- **阻塞级别**: {bt.level}",
            f"- **影响**: {bt.affected or '待评估'}",
            f"- **负责人**: {bt.owner}",
            "",
            "### 尝试记录",
            "",
            "| # | 策略 | 结果 | 时间 |",
            "|---|------|------|------|",
        ])
        for i, attempt in enumerate(bt.attempts, 1):
            lines.append(f"| {i} | {attempt.strategy} | {attempt.result} | {attempt.timestamp} |")
        lines.append("")
        if bt.unblock_conditions:
            lines.append("### 解除条件")
            lines.append("")
            for cond in bt.unblock_conditions:
                lines.append(f"- [ ] {cond}")
            lines.append("")

    (task_dir / "blocked-tasks.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


# --------------- task state management ---------------

def mark_task_done(task_dir: Path, task_id: str, evidence: str = "-") -> bool:
    """Mark a task as DONE in progress.md."""
    try:
        progress = parse_progress(task_dir)
        for task in progress.tasks:
            if task.task_id == task_id:
                task.status = "DONE"
                task.evidence = evidence
                task.last_update = datetime.now(BEIJING_TIMEZONE).strftime("%m-%d %H:%M")
                save_progress(progress, task_dir)
                return True
        return False
    except FileNotFoundError:
        return False


def mark_task_blocked(
    task_dir: Path,
    task_id: str,
    task_name: str,
    attempts: list[Attempt],
    unblock_conditions: list[str] | None = None,
    level: str = "中",
    affected: str = "",
) -> bool:
    """Record a blocked task in progress.md and blocked-tasks.md."""
    try:
        # Update progress.md
        progress = parse_progress(task_dir)
        for task in progress.tasks:
            if task.task_id == task_id:
                task.status = "BLOCKED"
                task.attempts = len(attempts)
                task.evidence = "见 blocked-tasks.md"
                task.last_update = datetime.now(BEIJING_TIMEZONE).strftime("%m-%d %H:%M")
                break
        else:
            return False
        save_progress(progress, task_dir)

        # Update blocked-tasks.md
        existing = parse_blocked_tasks(task_dir)
        existing_ids = {bt.task_id for bt in existing}
        if task_id in existing_ids:
            for bt in existing:
                if bt.task_id == task_id:
                    bt.attempts = attempts
                    bt.unblock_conditions = unblock_conditions or bt.unblock_conditions
        else:
            existing.append(BlockedTask(
                task_id=task_id,
                task_name=task_name,
                blocked_time=datetime.now(BEIJING_TIMEZONE).strftime("%Y-%m-%d %H:%M CST"),
                level=level,
                affected=affected,
                attempts=attempts,
                unblock_conditions=unblock_conditions or [],
            ))
        save_blocked_tasks(existing, task_dir)
        return True
    except FileNotFoundError:
        return False


def suggest_recovery_strategy(task_name: str, failed_attempts: list[Attempt]) -> str | None:
    """Suggest next recovery strategy based on failed attempts.

    This uses pattern matching on failure reasons to suggest alternatives.
    Returns None when no strategy can be suggested (should be handled by AI).
    """
    if not failed_attempts:
        return None

    failure_text = " ".join(a.result.lower() for a in failed_attempts)
    tried_strategies = {a.strategy.lower() for a in failed_attempts}

    strategy_map: list[tuple[list[str], str]] = [
        (["library", "package", "依赖", "import", "module not found"], "使用替代库或内置实现"),
        (["api", "endpoint", "404", "500", "timeout", "接口"], "使用 mock/fixture 绕过外部依赖"),
        (["permission", "权限", "denied", "access"], "先以最小权限实现核心逻辑，权限问题记录为阻塞项"),
        (["test", "测试", "assertion", "expect"], "简化测试范围，先验证核心功能再补边界测试"),
        (["build", "compile", "编译", "syntax"], "尝试最小可编译版本，逐步迭代"),
    ]

    for keywords, suggestion in strategy_map:
        if any(kw in failure_text for kw in keywords):
            if suggestion.lower() not in tried_strategies:
                return suggestion

    # Fallback: escalate to human review
    return "记录阻塞原因，建议人工介入评估"


def wave_summary(task_dir: Path) -> dict[str, dict[str, int]]:
    """Generate wave-level progress summary."""
    try:
        progress = parse_progress(task_dir)
    except FileNotFoundError:
        return {}

    summary: dict[str, dict[str, int]] = {}
    for task in progress.tasks:
        wave = task.wave or "未分配"
        if wave not in summary:
            summary[wave] = {"total": 0, "done": 0, "in_progress": 0, "blocked": 0, "todo": 0}
        summary[wave]["total"] += 1
        status_key = task.status.lower()
        if status_key == "done":
            summary[wave]["done"] += 1
        elif status_key == "in_progress":
            summary[wave]["in_progress"] += 1
        elif status_key == "blocked":
            summary[wave]["blocked"] += 1
        else:
            summary[wave]["todo"] += 1

    return summary


@dataclass
class TaskGraph:
    """从 CARDS.md 提取的依赖图节点。

    除依赖/文件边界外，additionally 携带可执行验收契约（验收命令 / 期望结果）
    与高风险人工闸门（风险等级 / 人工闸门），供 verify 与 mark-done 门禁使用。
    """
    task_id: str
    title: str
    deps: list[str] = field(default_factory=list)
    files: list[str] = field(default_factory=list)
    accept_cmd: str = ""      # 验收命令：DONE 前实跑
    expect: str = ""          # 期望结果：判定口径（如 `退出码 0`）
    risk_level: str = ""      # 风险等级：低 / 中 / 高
    human_gate: str = ""      # 人工闸门声明


# --------------- DAG: dependency resolution ---------------

_TASK_HEADER = re.compile(rf"^###\s+({_TASK_ID})[\s:]+(.+)")
_DEP_LINE = re.compile(r"-\s*(?:前置)?依赖\s*[：:]\s*(.+)")
_SCOPE_LINE = re.compile(r"-\s*可写边界\s*[：:]\s*(.+)")
_ACCEPT_CMD_LINE = re.compile(r"-\s*验收命令\s*[：:]\s*(.+)")
_EXPECT_LINE = re.compile(r"-\s*期望结果\s*[：:]\s*(.+)")
_RISK_LINE = re.compile(r"-\s*风险等级\s*[：:]\s*(.+)")
_HUMAN_GATE_LINE = re.compile(r"-\s*人工闸门\s*[：:]\s*(.+)")
# 从期望结果里抽取「退出码 N」；缺省判定为退出码 0
_EXIT_CODE_RE = re.compile(r"退出码\s*(\d+)")


def _parse_scope_tokens(raw: str) -> list[str]:
    """Parse scope string like 'src/api/** tests/test_api.py' into individual patterns."""
    parts = re.split(r"[\s,;；、]+", raw.strip())
    tokens = []
    for p in parts:
        p = p.strip().strip("`").strip('"').strip("'")
        if p and not p.startswith("[TODO"):
            tokens.append(p)
    return tokens


def parse_task_graph(task_dir: Path) -> list[TaskGraph]:
    """Parse CARDS.md to extract task dependencies and file boundaries."""
    cards_path = task_dir / "CARDS.md"
    path = cards_path if cards_path.exists() else task_dir / "TASKS.md"
    if not path.exists():
        raise FileNotFoundError(f"Neither CARDS.md nor TASKS.md found in {task_dir}")

    text = path.read_text(encoding="utf-8")
    graphs: list[TaskGraph] = []
    current: TaskGraph | None = None

    for line in text.splitlines():
        hdr = _TASK_HEADER.match(line.strip())
        if hdr:
            if current:
                graphs.append(current)
            current = TaskGraph(task_id=hdr.group(1), title=hdr.group(2).strip())
            continue
        if current is None:
            continue
        dep = _DEP_LINE.match(line.strip())
        if dep:
            dep_raw = dep.group(1).strip()
            if dep_raw and "无" not in dep_raw and "没有" not in dep_raw:
                current.deps = re.findall(_TASK_ID, dep_raw)
            continue
        scope = _SCOPE_LINE.match(line.strip())
        if scope:
            current.files = _parse_scope_tokens(scope.group(1))
            continue
        accept = _ACCEPT_CMD_LINE.match(line.strip())
        if accept:
            current.accept_cmd = _strip_placeholder(accept.group(1))
            continue
        expect = _EXPECT_LINE.match(line.strip())
        if expect:
            current.expect = _strip_placeholder(expect.group(1))
            continue
        risk = _RISK_LINE.match(line.strip())
        if risk:
            current.risk_level = _strip_placeholder(risk.group(1))
            continue
        gate = _HUMAN_GATE_LINE.match(line.strip())
        if gate:
            current.human_gate = _strip_placeholder(gate.group(1))

    if current:
        graphs.append(current)

    # C4 防静默失效：回落到 TASKS.md 时若解析出空图，多半是因为 TASKS.md 是
    # markdown 表格（无 `### 任务卡` 头），而非 CARDS.md 的任务卡格式。此时
    # 依赖/越界/拓扑判定会全部失真却不报错——必须显式报错，逼调用方提供 CARDS.md。
    if not graphs and path.name == "TASKS.md":
        raise ValueError(
            f"{path} 未解析出任何任务卡（`### <ID>` 头）。DAG 引擎需要 CARDS.md 的任务卡格式，"
            f"TASKS.md 的表格形态无法用于依赖/越界解析。请确认 {task_dir}/CARDS.md 存在。"
        )
    return graphs


def _strip_placeholder(raw: str) -> str:
    """去掉 `[TODO: ...]` 占位与包裹反引号，返回真实声明值（占位则返回空串）。"""
    value = raw.strip().strip("`").strip()
    if value.startswith("[TODO") or not value:
        return ""
    return value


def _expected_exit_code(expect: str) -> int:
    """从期望结果声明里解析目标退出码，缺省为 0。"""
    match = _EXIT_CODE_RE.search(expect)
    return int(match.group(1)) if match else 0


def _is_high_risk(risk_level: str) -> bool:
    """判断风险等级是否为高（含中文『高』或英文 high）。"""
    lowered = risk_level.lower()
    return "高" in risk_level or "high" in lowered


def topological_sort(tasks: list[TaskGraph]) -> list[list[str]]:
    """Kahn's algorithm: returns layers of concurrently-executable task groups.

    Each layer is a list of task IDs whose deps are all resolved by prior layers.
    """
    in_degree: dict[str, int] = {}
    children: dict[str, list[str]] = {}
    by_id: dict[str, TaskGraph] = {}

    for t in tasks:
        by_id[t.task_id] = t
        in_degree.setdefault(t.task_id, 0)

    for t in tasks:
        for dep in t.deps:
            if dep not in by_id:
                continue  # external dep, treat as satisfied
            in_degree[t.task_id] = in_degree.get(t.task_id, 0) + 1
            children.setdefault(dep, []).append(t.task_id)

    layers: list[list[str]] = []
    ready = sorted(tid for tid, deg in in_degree.items() if deg == 0)

    while ready:
        layers.append(sorted(ready))
        next_ready: list[str] = []
        for tid in ready:
            for child in children.get(tid, []):
                in_degree[child] -= 1
                if in_degree[child] == 0:
                    next_ready.append(child)
        ready = next_ready

    # Cycle detection: after Kahn's, unprocessed tasks form cycles
    flattened = {tid for layer in layers for tid in layer}
    if len(flattened) < len(tasks):
        cyclic = sorted({t.task_id for t in tasks} - flattened)
        raise ValueError(f"环形依赖: {', '.join(cyclic)}")

    return layers


def _resolve_deps(task_dir: Path) -> tuple[dict[str, list[str]], dict[str, str], dict[str, list[str]]]:
    """Return (dep_map, title_map, files_map) from CARDS.md."""
    tasks = parse_task_graph(task_dir)
    dep_map: dict[str, list[str]] = {t.task_id: t.deps for t in tasks}
    title_map: dict[str, str] = {t.task_id: t.title for t in tasks}
    files_map: dict[str, list[str]] = {t.task_id: t.files for t in tasks}
    return dep_map, title_map, files_map


def next_ready(task_dir: Path) -> list[str]:
    """Return task IDs that are ready to start (all deps DONE, status TODO)."""
    try:
        progress = parse_progress(task_dir)
    except FileNotFoundError:
        return []

    dep_map, _, _ = _resolve_deps(task_dir)
    done_ids: set[str] = set()

    for t in progress.tasks:
        if t.status == "DONE":
            done_ids.add(t.task_id)

    ready: list[str] = []
    for t in progress.tasks:
        if t.status != "TODO":
            continue
        deps = dep_map.get(t.task_id, [])
        if all(d in done_ids for d in deps):
            ready.append(t.task_id)

    return sorted(ready)


def propagate_blocked(task_dir: Path, blocked_id: str) -> list[str]:
    """Cascade BLOCKED status to all tasks that (directly or transitively) depend on blocked_id.

    Returns list of newly blocked task IDs.
    """
    dep_map, title_map, _ = _resolve_deps(task_dir)
    try:
        progress = parse_progress(task_dir)
    except FileNotFoundError:
        return []

    status: dict[str, str] = {t.task_id: t.status for t in progress.tasks}
    children: dict[str, list[str]] = {}
    for tid, deps in dep_map.items():
        for d in deps:
            children.setdefault(d, []).append(tid)

    # BFS from blocked_id
    newly_blocked: list[str] = []
    queue = [blocked_id]
    visited = {blocked_id}
    while queue:
        current = queue.pop(0)
        for child in children.get(current, []):
            if child in visited:
                continue
            if status.get(child) in ("TODO", "IN_PROGRESS"):
                newly_blocked.append(child)
                visited.add(child)
                queue.append(child)
            elif status.get(child) == "DONE":
                # DONE 是级联屏障：该任务已交付，其下游依赖的是这份已完成的产物，
                # 不因更上游阻塞而受牵连。故遇 DONE 即止，不再向其下游传播（H8）。
                visited.add(child)

    # Update progress
    for tid in newly_blocked:
        for t in progress.tasks:
            if t.task_id == tid:
                t.status = "BLOCKED"
                t.evidence = f"上游 {blocked_id} 阻塞"
                t.last_update = datetime.now(BEIJING_TIMEZONE).strftime("%m-%d %H:%M")
                break
    save_progress(progress, task_dir)

    # Update blocked-tasks.md for cascade records
    existing_blocked = parse_blocked_tasks(task_dir)
    existing_ids = {bt.task_id for bt in existing_blocked}
    for tid in newly_blocked:
        if tid not in existing_ids:
            existing_blocked.append(BlockedTask(
                task_id=tid,
                task_name=title_map.get(tid, tid),
                blocked_time=datetime.now(BEIJING_TIMEZONE).strftime("%Y-%m-%d %H:%M CST"),
                level="高" if blocked_id in dep_map.get(tid, []) else "中",
                affected="",
                attempts=[Attempt(strategy="上游阻塞传播", result=f"上游 {blocked_id} 阻塞导致 {tid} 无法启动", timestamp=datetime.now(BEIJING_TIMEZONE).strftime("%m-%d %H:%M"))],
                unblock_conditions=[f"上游 {blocked_id} 解除阻塞"],
            ))
    save_blocked_tasks(existing_blocked, task_dir)

    return newly_blocked


def _match_scope(pattern: str, path: str) -> bool:
    """Check if a file path falls within a declared scope pattern.

    Supports: file.py, dir/, dir/**, dir/*.ext, dir/sub/file.py.
    """
    pp = pattern.rstrip("/")

    # Exact file match
    if path == pp:
        return True

    # dir/** — 匹配 dir 本身或其下任意深度文件；必须补斜杠边界，
    # 否则 `src/api/**` 会误放行兄弟目录 `src/api-v2/...`（H6 fail-open）。
    if pp.endswith("/**"):
        base = pp[:-3]  # 去掉 '/**'
        return path == base or path.startswith(base + "/")
    if pp.endswith("/*"):
        prefix = pp[:-2]
        return path.startswith(prefix + "/") and not path.startswith(prefix + "//")

    # dir/ — 目录前缀；pp 已 rstrip('/')，同样补斜杠边界防兄弟目录误伤
    if pattern.endswith("/"):
        return path == pp or path.startswith(pp + "/")

    # dir/*.ext — glob extension match, single level only
    m = re.match(r"^(.+)/\*\.(\w+)$", pp)
    if m:
        prefix = m.group(1) + "/"
        if not path.startswith(prefix):
            return False
        rest = path[len(prefix):]
        return "/" not in rest and path.endswith("." + m.group(2))

    # Partial path match (e.g. src/auth/token_manager.py contains token_manager.py)
    if "/" in pp:
        return path == pp or path.startswith(pp + "/")

    return False


def validate_scope(task_dir: Path, task_id: str, touched_files: list[str]) -> list[str]:
    """Check if touched files are within the task's declared 可写边界.

    Returns list of out-of-scope file paths.
    Returns [':MISSING'] if no boundary declared at all (fail-closed — every file is a violation).
    """
    _, _, files_map = _resolve_deps(task_dir)
    allowed = files_map.get(task_id, [])
    if not allowed:
        return [":MISSING"]  # No boundaries declared → fail-closed

    violations = []
    for f in touched_files:
        if not any(_match_scope(pat, f) for pat in allowed):
            violations.append(f)
    return violations


# --------------- state machine ---------------

VALID_TRANSITIONS: dict[str, set[str]] = {
    "TODO": {"IN_PROGRESS", "BLOCKED"},  # BLOCKED: 规划阶段即可识别不可执行的任务
    "IN_PROGRESS": {"DONE", "BLOCKED"},
    "DONE": set(),            # terminal
    "BLOCKED": {"TODO", "IN_PROGRESS"},  # unblock → restart
}


def validate_transition(task_dir: Path, task_id: str, target: str) -> str | None:
    """Validate state transition. Returns None if valid, error message if invalid."""
    try:
        progress = parse_progress(task_dir)
    except FileNotFoundError:
        return f"progress.md not found in {task_dir}"

    current = None
    for t in progress.tasks:
        if t.task_id == task_id:
            current = t.status
            break

    if current is None:
        return f"task {task_id} not found in progress.md"

    allowed = VALID_TRANSITIONS.get(current, set())
    if target not in allowed:
        return f"非法状态跳转: {task_id} 从 {current} → {target}（合法跳转: {current} → {', '.join(sorted(allowed))}）"
    return None


def check_state_machine(task_dir: Path) -> list[str]:
    """Validate entire progress.md against state machine rules.

    Returns list of violations (empty = clean).
    """
    violations: list[str] = []
    try:
        progress = parse_progress(task_dir)
    except FileNotFoundError:
        return ["progress.md not found"]

    dep_map, _, _ = _resolve_deps(task_dir)
    in_progress_tasks: list[str] = []
    done_tasks: set[str] = set()

    for t in progress.tasks:
        if t.status == "IN_PROGRESS":
            in_progress_tasks.append(t.task_id)
        elif t.status == "DONE":
            done_tasks.add(t.task_id)

    # Rule 1: an IN_PROGRESS task's deps must all be DONE
    for tid in in_progress_tasks:
        for dep in dep_map.get(tid, []):
            if dep not in done_tasks:
                violations.append(f"{tid}: deps 未满足（{dep} 未 DONE）却处于 IN_PROGRESS")

    # Rule 2: no orphan BLOCKED without a reason in blocked-tasks.md
    blocked_ids = {t.task_id for t in progress.tasks if t.status == "BLOCKED"}
    if blocked_ids:
        try:
            existing = parse_blocked_tasks(task_dir)
            recorded_ids = {bt.task_id for bt in existing}
            missing = blocked_ids - recorded_ids
            for mid in missing:
                violations.append(f"{mid}: BLOCKED 但 blocked-tasks.md 中无记录")
        except Exception:
            pass

    # Rule 3: all tasks should be accounted for (no waves with 0 tasks should persist after scaffold)
    # (informational, not a violation)

    return violations


def execution_status(task_dir: Path) -> dict:
    """Return comprehensive execution status for Phase 3 loop.

    Returns dict with keys: next_ready, blocked_map, layers, summary, violations.
    """
    try:
        progress = parse_progress(task_dir)
    except FileNotFoundError:
        return {"error": "progress.md not found"}

    dep_map, title_map, files_map = _resolve_deps(task_dir)
    try:
        layers = topological_sort(parse_task_graph(task_dir))
    except ValueError as e:
        return {"error": f"DAG 有环: {e}。请检查 CARDS.md 中的依赖关系是否形成循环。"}
    ready = next_ready(task_dir)
    violations = check_state_machine(task_dir)

    blocked_map: dict[str, list[str]] = {}
    for t in progress.tasks:
        if t.status == "BLOCKED":
            blocked_map[t.task_id] = t.evidence

    return {
        "next_ready": ready,
        "blocked": blocked_map,
        "layers": [[tid for tid in layer] for layer in layers],
        "violations": violations,
        "summary": wave_summary(task_dir),
    }


def execute_start(task_dir: Path, task_id: str) -> tuple[bool, str]:
    """Start executing a task: validate deps, transition TODO→IN_PROGRESS.

    Returns (ok, message).
    """
    # Validate state transition
    err = validate_transition(task_dir, task_id, "IN_PROGRESS")
    if err:
        return False, err

    # Validate dependencies
    dep_map, _, _ = _resolve_deps(task_dir)
    try:
        progress = parse_progress(task_dir)
    except FileNotFoundError:
        return False, "progress.md not found"

    done_ids = {t.task_id for t in progress.tasks if t.status == "DONE"}
    blocked_ids = {t.task_id for t in progress.tasks if t.status == "BLOCKED"}
    for dep in dep_map.get(task_id, []):
        if dep in blocked_ids:
            return False, f"{task_id}: 依赖 {dep} 处于 BLOCKED 状态，无法启动"
        if dep not in done_ids:
            return False, f"{task_id}: 依赖 {dep} 未完成（当前状态: {next((t.status for t in progress.tasks if t.task_id == dep), 'unknown')}）"

    # Transition
    for t in progress.tasks:
        if t.task_id == task_id:
            t.status = "IN_PROGRESS"
            t.attempts = 0
            t.last_update = datetime.now(BEIJING_TIMEZONE).strftime("%m-%d %H:%M")
            break
    else:
        return False, f"task {task_id} not found"

    save_progress(progress, task_dir)
    return True, f"started {task_id}: TODO → IN_PROGRESS"


def get_task_graph(task_dir: Path, task_id: str) -> TaskGraph | None:
    """按 task_id 取单个任务节点，供 verify / mark-done 门禁读取契约字段。"""
    for t in parse_task_graph(task_dir):
        if t.task_id == task_id:
            return t
    return None


def run_verify(task_dir: Path, task_id: str) -> tuple[bool, str]:
    """实跑任务卡声明的验收命令，按期望结果里的退出码判定。

    返回 (ok, message)。未声明验收命令时返回 (False, ...) 提示补充——
    在全自动模式下，缺验收命令等于没有机器可校验的完成口径，视为不通过。
    """
    import subprocess

    task = get_task_graph(task_dir, task_id)
    if task is None:
        return False, f"task {task_id} not found in CARDS.md"
    if not task.accept_cmd:
        return False, f"{task_id}: 未声明『验收命令』，无法机器校验完成口径，请在 CARDS.md 补充"

    expected = _expected_exit_code(task.expect)
    # 验收命令按 repo root 相对路径书写（如 `pytest tests/test_x.py`），
    # 在当前工作目录（AI 调度时即 repo root）执行，不用 task_dir 派生路径。
    try:
        proc = subprocess.run(
            task.accept_cmd, shell=True,
            text=True, capture_output=True, timeout=600,
        )
    except subprocess.TimeoutExpired:
        return False, f"{task_id}: 验收命令超时（>600s）: {task.accept_cmd}"

    tail = (proc.stdout or proc.stderr or "").strip().splitlines()[-5:]
    tail_text = "\n".join(f"    {ln}" for ln in tail)
    if proc.returncode == expected:
        return True, f"{task_id}: 验收通过（退出码 {proc.returncode} == 期望 {expected}）\n{tail_text}"
    return False, (
        f"{task_id}: 验收失败（退出码 {proc.returncode} != 期望 {expected}）\n"
        f"    命令: {task.accept_cmd}\n{tail_text}"
    )


def record_skip_verify(task_dir: Path, task_id: str, reason: str, signoff: str = "") -> Path:
    """把一次 skip-verify 决定写入 durable ledger，供事后复盘。

    ledger 落在 task dir 下 evidence/skip-verify-ledger.json，
    ephemeral 环境重建后仍可保留「哪些任务跳过了机器验证、为什么」的线索。
    返回 ledger 路径。
    """
    ledger_path = task_dir / "evidence" / "skip-verify-ledger.json"
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    if ledger_path.exists():
        payload = json.loads(ledger_path.read_text(encoding="utf-8"))
    else:
        payload = {"version": 1, "entries": []}
    entries = [e for e in payload.get("entries", []) if e.get("task") != task_id]
    entries.append({
        "task": task_id,
        "reason": reason,
        "signoff": signoff or None,
        "recorded_at": datetime.now(BEIJING_TIMEZONE).strftime("%Y-%m-%d %H:%M CST"),
    })
    payload["entries"] = entries
    payload["updated_at"] = datetime.now(BEIJING_TIMEZONE).strftime("%Y-%m-%d %H:%M CST")
    ledger_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return ledger_path


if __name__ == "__main__":
    import argparse, sys as _sys

    parser = argparse.ArgumentParser(description="Task progress tracker with DAG engine for plan-doc-suite v2")
    sub = parser.add_subparsers(dest="command", required=True)

    summary_cmd = sub.add_parser("summary", help="Print wave-level summary")
    summary_cmd.add_argument("task_dir", help="Path to <slug>_tasks directory")

    mark_done_cmd = sub.add_parser("mark-done", help="Mark a task as DONE")
    mark_done_cmd.add_argument("task_dir", help="Path to <slug>_tasks directory")
    mark_done_cmd.add_argument("task_id", help="Task ID (e.g. PLN-001)")
    mark_done_cmd.add_argument("--evidence", default="-", help="Verification evidence")
    mark_done_cmd.add_argument("--human-approved", default="", help="高风险任务的人工签核标识（signoff owner）；风险等级为『高』时必填")
    mark_done_cmd.add_argument("--skip-verify", action="store_true", help="跳过验收命令实跑门禁（仅当卡片确无可执行验收命令时使用，须带 --skip-reason 留痕）")
    mark_done_cmd.add_argument("--skip-reason", default="", help="skip-verify 的原因，必填；写清为何无需/无法机器验证，供事后复盘")

    verify_cmd = sub.add_parser("verify", help="实跑任务卡声明的验收命令，按期望结果退出码判定")
    verify_cmd.add_argument("task_dir", help="Path to <slug>_tasks directory")
    verify_cmd.add_argument("task_id", help="Task ID")

    mark_blocked_cmd = sub.add_parser("mark-blocked", help="Record a blocked task")
    mark_blocked_cmd.add_argument("task_dir", help="Path to <slug>_tasks directory")
    mark_blocked_cmd.add_argument("task_id", help="Task ID")
    mark_blocked_cmd.add_argument("--name", default="", help="Task name")
    mark_blocked_cmd.add_argument("--attempts", default=3, type=int)
    mark_blocked_cmd.add_argument("--strategy", action="append", dest="strategies", default=[])
    mark_blocked_cmd.add_argument("--result", action="append", dest="results", default=[])
    mark_blocked_cmd.add_argument("--unblock", action="append", dest="unblock_conds", default=[])
    mark_blocked_cmd.add_argument("--level", default="中", choices=("高", "中", "低"))
    mark_blocked_cmd.add_argument("--affected", default="")

    next_ready_cmd = sub.add_parser("next-ready", help="List tasks whose deps are all satisfied")
    next_ready_cmd.add_argument("task_dir")

    propagate_cmd = sub.add_parser("propagate", help="Cascade BLOCKED to downstream")
    propagate_cmd.add_argument("task_dir")
    propagate_cmd.add_argument("blocked_id")

    deps_cmd = sub.add_parser("deps", help="Show dependency graph")
    deps_cmd.add_argument("task_dir")

    validate_scope_cmd = sub.add_parser("validate-scope", help="Check scope violations")
    validate_scope_cmd.add_argument("task_dir")
    validate_scope_cmd.add_argument("task_id")
    validate_scope_cmd.add_argument("--files", nargs="+", required=True)

    start_cmd = sub.add_parser("start", help="Start executing a task (TODO→IN_PROGRESS, validates deps)")
    start_cmd.add_argument("task_dir")
    start_cmd.add_argument("task_id")

    check_cmd = sub.add_parser("check", help="Validate entire state machine consistency")
    check_cmd.add_argument("task_dir")

    status_cmd = sub.add_parser("status", help="Full execution status: next-ready, blocks, layers, violations")
    status_cmd.add_argument("task_dir")

    args = parser.parse_args()

    task_dir = Path(args.task_dir) if hasattr(args, "task_dir") else None

    # C4 防静默失效：需要任务图的命令，先做一次预解析守卫，把 parse_task_graph
    # 的 FileNotFoundError/ValueError（如 CARDS.md 缺失、回落 TASKS.md 空图）
    # 统一转成干净的 [ERROR] + exit=1，而非裸 traceback。
    if task_dir is not None and args.command in {
        "next-ready", "status", "check", "propagate", "deps", "validate-scope",
    }:
        try:
            parse_task_graph(task_dir)
        except (FileNotFoundError, ValueError) as _e:
            print(f"[ERROR] {_e}")
            _sys.exit(1)

    if args.command == "summary":
        s = wave_summary(task_dir)
        print(json.dumps(s, indent=2, ensure_ascii=False) if s else "No progress data found.")

    elif args.command == "start":
        ok, msg = execute_start(task_dir, args.task_id)
        if ok:
            print(f"[OK] {msg}")
            ready = next_ready(task_dir)
            if ready:
                print(f"next-ready: {', '.join(ready)}")
        else:
            print(f"[ERROR] {msg}")
            _sys.exit(1)

    elif args.command == "check":
        violations = check_state_machine(task_dir)
        if violations:
            print("[ERROR] State machine violations:")
            for v in violations:
                print(f"  - {v}")
            _sys.exit(1)
        else:
            print("[OK] State machine consistent")

    elif args.command == "status":
        s = execution_status(task_dir)
        if "error" in s:
            print(f"[ERROR] {s['error']}")
            _sys.exit(1)
        print("=== 执行状态 ===")
        if s["violations"]:
            print("状态机违规:")
            for v in s["violations"]:
                print(f"  ⚠ {v}")
        print(f"next-ready: {s['next_ready'] or '[]'}")
        print(f"blocked: {json.dumps(s['blocked'], ensure_ascii=False)}")
        print(f"layers: {json.dumps(s['layers'], ensure_ascii=False)}")
        print(f"summary: {json.dumps(s['summary'], indent=2, ensure_ascii=False)}")

    elif args.command == "verify":
        ok, msg = run_verify(task_dir, args.task_id)
        print(f"{'[OK]' if ok else '[FAIL]'} {msg}")
        if not ok:
            _sys.exit(1)

    elif args.command == "mark-done":
        err = validate_transition(task_dir, args.task_id, "DONE")
        if err:
            print(f"[ERROR] {err}")
            _sys.exit(1)

        # 门禁 1：高风险任务必须带人工签核，防止 AI 在全自动模式下擅自收口高危变更
        task_graph = get_task_graph(task_dir, args.task_id)
        if task_graph is not None and _is_high_risk(task_graph.risk_level):
            if not args.human_approved:
                print(
                    f"[ERROR] {args.task_id} 风险等级为『{task_graph.risk_level}』，"
                    "mark-done 前必须人工确认。请带 --human-approved <signoff> 重试。"
                )
                _sys.exit(1)

        # 门禁 2：声明了验收命令的任务，DONE 前必须实跑通过。
        # 逃生口 --skip-verify 仅限「确无可执行验收命令」的任务（如纯文档/人肉目测），
        # 且必须带 --skip-reason 留痕——静默跳过会退化成 AI 自评放水。
        # 注意：验证失败 / 任务达不成，应走 mark-blocked 记录阻塞，而非 skip-verify。
        skip_recorded = False
        if task_graph is not None and task_graph.accept_cmd:
            if args.skip_verify:
                if not args.skip_reason.strip():
                    print(
                        f"[ERROR] {args.task_id} 使用 --skip-verify 必须带 --skip-reason 说明原因（供事后复盘）。"
                        "若任务是执行失败/达不成，请改用 mark-blocked 记录阻塞。"
                    )
                    _sys.exit(1)
                record_skip_verify(task_dir, args.task_id, args.skip_reason.strip(), args.human_approved)
                skip_recorded = True
                print(f"[WARN] {args.task_id} 跳过验收实跑（已留痕 evidence/skip-verify-ledger.json）：{args.skip_reason.strip()}")
            else:
                v_ok, v_msg = run_verify(task_dir, args.task_id)
                print(f"{'[OK]' if v_ok else '[FAIL]'} verify: {v_msg}")
                if not v_ok:
                    print(f"[ERROR] {args.task_id} 验收未通过，拒绝 mark-done。修复后重试；确无可执行验收命令时用 --skip-verify + --skip-reason。")
                    _sys.exit(1)

        evidence = args.evidence
        if skip_recorded:
            evidence = f"[SKIP-VERIFY] {evidence} | 跳过原因: {args.skip_reason.strip()}"
        if args.human_approved:
            evidence = f"{evidence} | 人工签核: {args.human_approved}"
        ok = mark_task_done(task_dir, args.task_id, evidence)
        if ok:
            print(f"[OK] mark-done {args.task_id}")
            ready = next_ready(task_dir)
            if ready:
                print(f"next-ready: {', '.join(ready)}")
        else:
            print(f"[ERROR] task {args.task_id} not found in progress.md")
            _sys.exit(1)

    elif args.command == "mark-blocked":
        err = validate_transition(task_dir, args.task_id, "BLOCKED")
        if err:
            print(f"[ERROR] {err}")
            _sys.exit(1)
        attempts = []
        for i in range(args.attempts):
            strat = args.strategies[i] if i < len(args.strategies) else f"策略 {i+1}"
            result = args.results[i] if i < len(args.results) else "未记录"
            attempts.append(Attempt(strategy=strat, result=result,
                timestamp=datetime.now(BEIJING_TIMEZONE).strftime("%m-%d %H:%M")))
        ok = mark_task_blocked(
            task_dir, args.task_id, args.name or args.task_id,
            attempts=attempts, unblock_conditions=args.unblock_conds or None,
            level=args.level, affected=args.affected)
        if ok:
            print(f"[OK] mark-blocked {args.task_id}")
            newly = propagate_blocked(task_dir, args.task_id)
            if newly:
                print("propagated:")
                for tid in newly:
                    print(f"  BLOCKED: {tid} (cascade)")
            ready = next_ready(task_dir)
            if ready:
                print(f"next-ready: {', '.join(ready)}")
        else:
            print(f"[ERROR] task {args.task_id} not found")
            _sys.exit(1)

    elif args.command == "next-ready":
        ready = next_ready(task_dir)
        if ready:
            print("\n".join(ready))

    elif args.command == "propagate":
        newly = propagate_blocked(task_dir, args.blocked_id)
        if newly:
            for tid in newly:
                print(f"BLOCKED: {tid} (cascade from {args.blocked_id})")
        else:
            print(f"No downstream tasks.")

    elif args.command == "deps":
        try:
            tasks = parse_task_graph(task_dir)
            layers = topological_sort(tasks)
        except (ValueError, FileNotFoundError) as e:
            print(f"[ERROR] {e}")
            _sys.exit(1)
        print("Dependency layers:")
        for i, lyr in enumerate(layers):
            print(f"  Layer {i+1}: {', '.join(lyr)}")
        print("Detail:")
        for t in tasks:
            print(f"  {t.task_id}: deps={t.deps or '[]'} files={t.files or '[]'}")

    elif args.command == "validate-scope":
        violations = validate_scope(task_dir, args.task_id, args.files)
        if ":MISSING" in violations:
            print(f"[WARN] {args.task_id}: 未声明可写边界，无法校验。请在 CARDS.md 中补充。")
            _sys.exit(2)
        if not violations:
            print(f"[OK] {args.task_id}: all files within boundary")
        else:
            print(f"[VIOLATION] {args.task_id}: out-of-scope:")
            for v in violations:
                print(f"  - {v}")
            _sys.exit(1)
