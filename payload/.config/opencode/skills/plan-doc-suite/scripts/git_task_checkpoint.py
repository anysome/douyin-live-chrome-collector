#!/usr/bin/env python3
"""Create a task-scoped Git checkpoint commit without touching unrelated changes."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

EnvMap = dict[str, str]
GitResult = subprocess.CompletedProcess[str]
BEIJING_TIMEZONE = ZoneInfo("Asia/Shanghai")
DEFAULT_MESSAGE_LANGUAGE = "zh"
# 默认受保护分支：全自动模式下禁止把 checkpoint 直推到这些分支，
# 避免误伤协作主干。可用 --protected-branch 追加，或 --allow-protected-push 显式豁免。
DEFAULT_PROTECTED_BRANCHES = ("main", "master", "release", "develop")
PROTECTED_BRANCH_ENV = "PLAN_DOC_SUITE_PROTECTED_BRANCHES"
# Trunk 直推门禁：声明 trunk 后，该分支从「禁直推」变为「按 push gate 判定放行」。
# force / non-fast-forward / 删分支等协作保护在所有模式下永不下线。
TRUNK_BRANCH_ENV = "PLAN_DOC_SUITE_TRUNK_BRANCH"
PUSH_GATE_ENV = "PLAN_DOC_SUITE_PUSH_GATE"
PUSH_GATE_MODES = ("branch", "machine", "ai", "off")
DEFAULT_PUSH_GATE = "branch"


def run_command(
    cmd: list[str],
    cwd: Path,
    env: EnvMap | None = None,
    check: bool = True,
) -> GitResult:
    return subprocess.run(
        cmd,
        cwd=cwd,
        env=env,
        check=check,
        text=True,
        capture_output=True,
    )


def git(
    repo_root: Path,
    *args: str,
    env: EnvMap | None = None,
    check: bool = True,
) -> GitResult:
    return run_command(["git", *args], cwd=repo_root, env=env, check=check)


def repo_root_for(path: Path) -> Path:
    if path.is_file():
        path = path.parent
    result = git(path, "rev-parse", "--show-toplevel")
    return Path(result.stdout.strip()).resolve()


def has_head(repo_root: Path) -> bool:
    result = git(repo_root, "rev-parse", "--verify", "HEAD", check=False)
    return result.returncode == 0


def resolve_repo_path(repo_root: Path, value: str) -> str:
    candidate = Path(value)
    if not candidate.is_absolute():
        candidate = repo_root / candidate
    resolved = candidate.resolve(strict=False)
    try:
        resolved.relative_to(repo_root)
    except ValueError as exc:
        raise ValueError(f"path escapes repository root: {value}") from exc
    return resolved.relative_to(repo_root).as_posix()


def infer_push_target(repo_root: Path, branch: str, remote: str | None) -> tuple[str, bool]:
    upstream = git(
        repo_root,
        "rev-parse",
        "--abbrev-ref",
        "--symbolic-full-name",
        "@{upstream}",
        check=False,
    )
    if upstream.returncode == 0:
        return "", False

    if remote:
        return remote, True

    remotes = git(repo_root, "remote").stdout.splitlines()
    if "origin" in remotes:
        return "origin", True
    if len(remotes) == 1:
        return remotes[0], True
    raise RuntimeError(
        "push requested but no upstream is configured and no unambiguous remote is available"
    )


def checkpoint_changed_files(
    repo_root: Path,
    rel_files: list[str],
    env: EnvMap,
) -> list[str]:
    git(repo_root, "add", "-A", "--", *rel_files, env=env)
    changed = [
        line.strip()
        for line in git(repo_root, "diff", "--cached", "--name-only", env=env).stdout.splitlines()
        if line.strip()
    ]
    if not changed:
        raise RuntimeError("No staged changes were found for the requested files.")

    unexpected = sorted(set(changed) - set(rel_files))
    if unexpected:
        raise RuntimeError(
            "The isolated index contains paths outside the requested file list: "
            + ", ".join(unexpected)
        )
    return changed


def create_checkpoint_commit(
    repo_root: Path,
    rel_files: list[str],
    message: str,
) -> tuple[str, list[str]]:
    with tempfile.TemporaryDirectory(prefix="plan-doc-suite-index-") as temp_dir:
        env: EnvMap = os.environ.copy()
        env["GIT_INDEX_FILE"] = str(Path(temp_dir) / "index")

        if has_head(repo_root):
            git(repo_root, "read-tree", "HEAD", env=env)

        changed = checkpoint_changed_files(repo_root, rel_files, env)
        commit = git(
            repo_root,
            "-c",
            "commit.gpgsign=false",
            "commit",
            "-m",
            message,
            env=env,
        )
    git(repo_root, "add", "-A", "--", *changed)
    return commit.stdout.strip(), changed


def resolve_protected_branches(extra: list[str] | None, env: EnvMap | None = None) -> set[str]:
    """汇总受保护分支：内置默认 + 环境变量 + CLI 追加，全部小写去空白。"""
    active_env = os.environ if env is None else env
    branches = set(DEFAULT_PROTECTED_BRANCHES)
    env_value = active_env.get(PROTECTED_BRANCH_ENV, "")
    for token in env_value.replace(",", " ").split():
        if token.strip():
            branches.add(token.strip().lower())
    for token in extra or []:
        if token.strip():
            branches.add(token.strip().lower())
    return branches


def guard_protected_branch(
    branch: str,
    extra_protected: list[str] | None,
    allow_protected: bool,
) -> None:
    """协同保护：全自动模式下禁止把 checkpoint 直推受保护分支。

    误推主干是人机协同里最难挽回的操作之一，故默认拒绝，需 --allow-protected-push
    显式豁免。这样 AI 无法在无人值守时把波次 commit 直推到 main/master。
    """
    if allow_protected:
        return
    protected = resolve_protected_branches(extra_protected)
    if branch.strip().lower() in protected:
        raise RuntimeError(
            f"拒绝直推受保护分支 '{branch}'（受保护集合: {', '.join(sorted(protected))}）。"
            "人机协同下请推送到任务/波次分支再走 PR 合并；确需直推请显式加 --allow-protected-push。"
        )


def resolve_trunk_branch(override: str | None, env: EnvMap | None = None) -> str:
    """解析 trunk 分支名：CLI 优先，其次环境变量，默认空（未声明）。

    声明 trunk 后，该分支从「一刀切禁直推」变为「按 push gate 判定放行」，
    让「直接在 main 上用 AI 自动执行」成为一等场景。
    """
    active_env = os.environ if env is None else env
    value = (override or active_env.get(TRUNK_BRANCH_ENV, "")).strip().lower()
    return value


def resolve_push_gate(override: str | None, env: EnvMap | None = None) -> str:
    """解析 push gate 模式：CLI 优先，其次环境变量，默认 branch（现状=禁直推）。"""
    active_env = os.environ if env is None else env
    value = (override or active_env.get(PUSH_GATE_ENV, "") or DEFAULT_PUSH_GATE).strip().lower()
    if value not in PUSH_GATE_MODES:
        raise RuntimeError(
            f"未知 push gate 模式 '{value}'（合法: {', '.join(PUSH_GATE_MODES)}）"
        )
    return value


def push_gate_token_path(repo_root: Path) -> Path:
    """gate token 落点：住在 .git/ 内，本地、不被 commit、不污染 trunk、clone 不携带。"""
    git_dir = git(repo_root, "rev-parse", "--git-dir").stdout.strip()
    git_dir_path = Path(git_dir)
    if not git_dir_path.is_absolute():
        git_dir_path = (repo_root / git_dir_path).resolve()
    return git_dir_path / "plan-doc-suite" / "push-gate-token.json"


def issue_push_gate_token(repo_root: Path, commit_sha: str, mode: str, reviewer: str) -> Path:
    """签发绑定 commit SHA 的 gate token。校验通过后由脚本自身写入。

    绑 SHA 是门禁的牙齿：AI 无法为尚不存在的 commit 预造 token；
    收口后若又追加提交，SHA 变了 token 即失效 → hook 自动拦下。
    """
    token_path = push_gate_token_path(repo_root)
    token_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "sha": commit_sha,
        "mode": mode,
        "reviewer": reviewer,
        "issued_at": git_timestamp(),
    }
    token_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return token_path


def run_machine_gate(repo_root: Path, task_dir: Path) -> tuple[bool, str]:
    """machine 门禁：对 task dir 跑 validate --mode wave-closeout，且本波次不得有 skip-verify 任务。

    两道检查都通过才签发 token（修 C2）：
    1. validate 收口档全绿（DONE 卡声明验收命令 + 追溯矩阵 + review 占位/BLOCK 处置）；
    2. 本波次无 [SKIP-VERIFY] 任务——直推 trunk 是高敏感操作，未真跑过验收的任务
       不应享受 machine 自动放行；确需直推必须人工 --allow-protected-push。
    """
    script_dir = Path(__file__).resolve().parent
    proc = subprocess.run(
        [sys.executable, str(script_dir / "validate_doc_pack.py"),
         "--task-dir", str(task_dir), "--mode", "wave-closeout"],
        cwd=repo_root, text=True, capture_output=True,
    )
    out = (proc.stdout or "") + (proc.stderr or "")
    if proc.returncode != 0:
        return False, out.strip()

    # 第二道：扫 progress.md，本波次不得有跳过验收实跑的任务
    progress = task_dir / "progress.md"
    skipped: list[str] = []
    if progress.exists():
        for line in progress.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped.startswith("|") and "[SKIP-VERIFY]" in stripped:
                tid = stripped.strip("|").split("|")[0].strip()
                skipped.append(tid)
    if skipped:
        return False, (
            f"machine 门禁：本波次存在跳过验收实跑的任务 {skipped}（[SKIP-VERIFY]）。"
            "直推 trunk 要求所有任务真跑过验收；含 skip 的波次须人工 --allow-protected-push 直推，或改走 PR 分支。"
        )
    return True, out.strip()


def guard_push_with_gate(
    repo_root: Path,
    branch: str,
    commit_sha: str,
    task_dir: Path | None,
    trunk: str,
    gate_mode: str,
    reviewer: str,
    extra_protected: list[str] | None,
    allow_protected: bool,
) -> None:
    """统一 push 门禁：区分「协作保护」与「trunk 直推落地」两件事。

    - allow_protected（逃生阀）→ 全放行。
    - branch == 声明的 trunk → 按 push gate 判定：
        branch  → 拒绝直推（维持现状，走 PR 分支）
        machine → 跑 wave-closeout validate，全绿才签发绑定 SHA 的 token 并放行
        ai      → 需 reviewer 记录 no findings，签发 token（记 reviewer）后放行
        off     → 无条件放行（签发 off token 供 hook backstop 校验）
    - 其余受保护分支（非 trunk）→ 沿用 guard_protected_branch（禁直推）。
    - force / non-fast-forward / 删分支：不在脚本内判定，由 pre-push hook backstop。
    """
    if allow_protected:
        return

    if trunk and branch.strip().lower() == trunk:
        if gate_mode == "off":
            issue_push_gate_token(repo_root, commit_sha, "off", reviewer or "off")
            return
        if gate_mode == "branch":
            raise RuntimeError(
                f"push gate=branch：拒绝直推 trunk '{branch}'。请走任务/波次分支 + PR；"
                f"若要在 trunk 上自动落地，设 {PUSH_GATE_ENV}=machine（机器审核）或 ai（AI 复核）。"
            )
        if gate_mode == "machine":
            if task_dir is None:
                raise RuntimeError(
                    "push gate=machine 需要 task dir 做机器校验；波次收口请传 --ownership-map。"
                )
            ok, detail = run_machine_gate(repo_root, task_dir)
            if not ok:
                raise RuntimeError(
                    f"push gate=machine：wave-closeout 校验未通过，拒绝直推 trunk '{branch}'。\n{detail}"
                )
            issue_push_gate_token(repo_root, commit_sha, "machine", "machine")
            return
        if gate_mode == "ai":
            if not reviewer.strip():
                raise RuntimeError(
                    "push gate=ai：需带 --reviewer <标识> 记录 AI Reviewer 复核 no findings 后方可直推 trunk。"
                )
            if task_dir is None:
                raise RuntimeError(
                    "push gate=ai 需要 task dir 做机器校验；波次收口请传 --ownership-map。"
                )
            # ai 门禁＝machine 校验（validate 全绿 + 无 skip-verify）＋记录 reviewer（修 C3）
            ok, detail = run_machine_gate(repo_root, task_dir)
            if not ok:
                raise RuntimeError(
                    f"push gate=ai：机器校验未通过（reviewer={reviewer.strip()}），拒绝直推 trunk '{branch}'。\n{detail}"
                )
            issue_push_gate_token(repo_root, commit_sha, "ai", reviewer.strip())
            return

    # 非 trunk 的受保护分支：维持禁直推
    guard_protected_branch(branch, extra_protected, allow_protected)


def push_checkpoint(repo_root: Path, branch: str, remote: str | None) -> str:
    target_remote, set_upstream = infer_push_target(repo_root, branch, remote)
    if set_upstream:
        git(repo_root, "push", "-u", target_remote, branch)
        return f"[OK] Pushed to {target_remote}/{branch}"

    git(repo_root, "push")
    return "[OK] Pushed to upstream"


def resolve_requested_files(repo_root: Path, files: list[str]) -> list[str]:
    return [resolve_repo_path(repo_root, item) for item in files]


def current_branch(repo_root: Path, override: str | None) -> str:
    branch = override or git(repo_root, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    if branch == "HEAD":
        raise RuntimeError("Detached HEAD is not supported for checkpoint pushes.")
    return branch


def resolve_optional_repo_path(repo_root: Path, value: str | None) -> Path | None:
    if value is None:
        return None
    candidate = Path(value)
    if not candidate.is_absolute():
        candidate = repo_root / candidate
    return candidate.resolve()


def load_json_file(path: Path, default: dict[str, object]) -> dict[str, object]:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def save_json_file(path: Path, payload: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def pending_checkpoint_store_path(ownership_map: Path) -> Path:
    return ownership_map.parent / "evidence" / "runtime-pending-checkpoints.json"


def load_pending_checkpoint_store(ownership_map: Path) -> dict[str, object]:
    default_payload = {"version": 1, "entries": {}, "updated_at": None}
    current = pending_checkpoint_store_path(ownership_map)
    if current.exists():
        return load_json_file(current, default_payload)
    return default_payload


def save_pending_checkpoint_store(ownership_map: Path, payload: dict[str, object]) -> None:
    save_json_file(pending_checkpoint_store_path(ownership_map), payload)


def clear_pending_checkpoint_store_if_empty(ownership_map: Path, payload: dict[str, object]) -> None:
    entries = payload.get("entries", {})
    if isinstance(entries, dict) and not entries:
        path = pending_checkpoint_store_path(ownership_map)
        if path.exists():
            path.unlink()
        return
    save_pending_checkpoint_store(ownership_map, payload)


def mark_ownership_map_pending(ownership_map: Path, task_id: str) -> bool:
    payload = json.loads(ownership_map.read_text(encoding="utf-8"))
    updated = False
    for entry in payload.get("entries", []):
        if entry.get("task") != task_id:
            continue
        entry["last_checkpoint_commit"] = "pending"
        entry["updated_at"] = git_timestamp()
        updated = True
    if not updated:
        return False
    payload["updated_at"] = git_timestamp()
    ownership_map.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return True


def record_pending_checkpoint(ownership_map: Path, task_id: str, commit_sha: str) -> None:
    payload = load_pending_checkpoint_store(ownership_map)
    entries = payload.get("entries", {})
    if not isinstance(entries, dict):
        entries = {}
    entries[task_id] = {
        "commit_sha": commit_sha,
        "recorded_at": git_timestamp(),
    }
    payload["entries"] = entries
    payload["updated_at"] = git_timestamp()
    save_pending_checkpoint_store(ownership_map, payload)


def finalize_pending_ownership_map(ownership_map: Path) -> tuple[list[str], list[str]]:
    payload = json.loads(ownership_map.read_text(encoding="utf-8"))
    pending_store = load_pending_checkpoint_store(ownership_map)
    store_entries = pending_store.get("entries", {})
    if not isinstance(store_entries, dict):
        store_entries = {}

    finalized: list[str] = []
    unresolved: list[str] = []
    updated = False

    for entry in payload.get("entries", []):
        if entry.get("last_checkpoint_commit") != "pending":
            continue
        task_id = str(entry.get("task") or "").strip()
        if not task_id:
            unresolved.append("<unknown>")
            continue
        checkpoint_meta = store_entries.get(task_id)
        commit_sha = checkpoint_meta.get("commit_sha") if isinstance(checkpoint_meta, dict) else None
        if not commit_sha:
            unresolved.append(task_id)
            continue
        entry["last_checkpoint_commit"] = str(commit_sha)
        entry["updated_at"] = git_timestamp()
        finalized.append(task_id)
        updated = True

    if updated:
        payload["updated_at"] = git_timestamp()
        ownership_map.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        for task_id in finalized:
            store_entries.pop(task_id, None)
        pending_store["entries"] = store_entries
        pending_store["updated_at"] = git_timestamp()
        clear_pending_checkpoint_store_if_empty(ownership_map, pending_store)

    return finalized, unresolved


def git_timestamp() -> str:
    return datetime.now(BEIJING_TIMEZONE).isoformat()


def default_checkpoint_message(
    task_id: str | None,
    language: str = DEFAULT_MESSAGE_LANGUAGE,
) -> str:
    normalized_language = language.strip().lower() or DEFAULT_MESSAGE_LANGUAGE
    if normalized_language not in {"zh", "en"}:
        normalized_language = DEFAULT_MESSAGE_LANGUAGE

    if task_id:
        if normalized_language == "en":
            return f"chore(task): complete {task_id} task checkpoint"
        return f"chore(task): 完成 {task_id} 任务检查点"

    if normalized_language == "en":
        return "chore(cycle): wave closeout [请用 --message 补充本波业务成果]"
    return "chore(cycle): 波次收口 [请用 --message 补充本波交付的业务成果，勿用「验证通过」套话]"


def resolve_commit_message(
    explicit_message: str | None,
    task_id: str | None,
    language: str = DEFAULT_MESSAGE_LANGUAGE,
) -> str:
    if explicit_message and explicit_message.strip():
        return explicit_message.strip()
    return default_checkpoint_message(task_id=task_id, language=language)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Commit only the explicitly listed task or cycle files by using an isolated index"
        )
    )
    parser.add_argument(
        "--repo",
        default=".",
        help="Any path inside the target Git repository (defaults to current directory)",
    )
    parser.add_argument(
        "--message",
        help=(
            "Commit message for the checkpoint commit; when omitted, plan-doc-suite "
            "auto-generates a Chinese message by default"
        ),
    )
    parser.add_argument(
        "--message-language",
        choices=("zh", "en"),
        default=DEFAULT_MESSAGE_LANGUAGE,
        help=(
            "Language to use for the auto-generated checkpoint message when --message "
            "is omitted; defaults to zh"
        ),
    )
    parser.add_argument(
        "--file",
        dest="files",
        action="append",
        required=True,
        help="Repository-relative or absolute path to include in the checkpoint commit",
    )
    parser.add_argument(
        "--push",
        action="store_true",
        help="Push the resulting commit after it is created",
    )
    parser.add_argument(
        "--protected-branch",
        dest="protected_branches",
        action="append",
        default=[],
        help="追加受保护分支（可重复）；直推这些分支会被拒绝，除非加 --allow-protected-push",
    )
    parser.add_argument(
        "--allow-protected-push",
        action="store_true",
        help="显式豁免受保护分支门禁，允许直推 main/master 等（人机协同下慎用）",
    )
    parser.add_argument(
        "--push-gate",
        choices=PUSH_GATE_MODES,
        help=(
            "trunk 直推门禁模式：branch(默认,禁直推走PR) / machine(验证全绿签发token放行) / "
            "ai(AI Reviewer 复核 no findings 放行) / off(无条件放行)；"
            f"未指定时读环境变量 {PUSH_GATE_ENV}，仍无则 {DEFAULT_PUSH_GATE}"
        ),
    )
    parser.add_argument(
        "--trunk-branch",
        help=f"声明 trunk 分支名（如 main）；未指定时读环境变量 {TRUNK_BRANCH_ENV}",
    )
    parser.add_argument(
        "--reviewer",
        default="",
        help="ai 门禁模式下记录复核者标识；machine 模式忽略",
    )
    parser.add_argument(
        "--remote",
        help="Remote to use when no upstream is configured; defaults to origin or the sole remote",
    )
    parser.add_argument(
        "--branch",
        help="Branch name to push when no upstream is configured; defaults to the current branch",
    )
    parser.add_argument(
        "--task-id",
        help="Task identifier to update in the durable ownership map after a checkpoint commit",
    )
    parser.add_argument(
        "--ownership-map",
        help=(
            "Repository-relative or absolute path to the durable plan ownership map; "
            "task checkpoints mark matching tasks as pending and write actual SHAs to "
            "a repo-relative runtime ledger under task evidence/, and cycle closeout "
            "finalizes pending task SHAs before the wrap-up commit"
        ),
    )
    return parser


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    return build_parser().parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    repo_root = repo_root_for(Path(args.repo).resolve())
    commit_message = resolve_commit_message(
        explicit_message=args.message,
        task_id=args.task_id,
        language=args.message_language,
    )

    # Resolve ownership-map path — include it in the commit for atomicity
    ownership_map = resolve_optional_repo_path(repo_root, args.ownership_map)
    ownership_map_marked_pending = False
    finalized_tasks: list[str] = []
    if ownership_map is not None and ownership_map.exists():
        if args.task_id is not None:
            ownership_map_marked_pending = mark_ownership_map_pending(ownership_map, args.task_id)
        else:
            finalized_tasks, unresolved_tasks = finalize_pending_ownership_map(ownership_map)
            if unresolved_tasks:
                print(
                    "[ERROR] ownership-map.json 仍有 pending checkpoint 无法回填真实 SHA: "
                    + ", ".join(unresolved_tasks)
                    + "。请确认对应任务 checkpoint 已成功创建，并检查 task dir 下的 "
                    + "evidence/runtime-pending-checkpoints.json。",
                    file=sys.stderr,
                )
                return 1

    try:
        rel_files = resolve_requested_files(repo_root, args.files)
    except (RuntimeError, ValueError) as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    # Always include ownership-map in the commit if it exists
    if ownership_map is not None and ownership_map.exists():
        ownership_rel = resolve_repo_path(repo_root, str(ownership_map))
        if ownership_rel not in rel_files:
            rel_files = rel_files + [ownership_rel]

    try:
        commit_output, changed = create_checkpoint_commit(repo_root, rel_files, commit_message)
    except (RuntimeError, ValueError) as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    commit_sha = git(repo_root, "rev-parse", "HEAD").stdout.strip()

    if ownership_map is not None and args.task_id is not None and ownership_map.exists() and ownership_map_marked_pending:
        record_pending_checkpoint(ownership_map, args.task_id, commit_sha)

    print(commit_output)
    print(f"[OK] Checkpoint commit: {commit_sha}")
    print("[OK] Checkpoint files:")
    for item in changed:
        print(f" - {item}")
    if ownership_map is not None and args.task_id is not None and ownership_map.exists():
        print(
            "[OK] ownership-map committed (pending); actual SHA durably recorded in "
            f"{pending_checkpoint_store_path(ownership_map)} and finalized at wave closeout"
        )
    if finalized_tasks:
        print(f"[OK] Finalized pending checkpoint SHA: {', '.join(finalized_tasks)}")

    if args.push:
        try:
            branch = current_branch(repo_root, args.branch)
            trunk = resolve_trunk_branch(args.trunk_branch)
            gate_mode = resolve_push_gate(args.push_gate)
            # task dir 由 ownership-map 所在目录推导，供 machine 门禁跑 wave-closeout 校验
            task_dir = ownership_map.parent if ownership_map is not None else None
            # 统一 push 门禁：协作保护（force/删分支交 hook backstop）+ trunk 直推按 gate 判定
            guard_push_with_gate(
                repo_root, branch, commit_sha, task_dir, trunk, gate_mode,
                args.reviewer or "", args.protected_branches, args.allow_protected_push,
            )
            print(push_checkpoint(repo_root, branch, args.remote))
        except RuntimeError as exc:
            print(f"[ERROR] {exc}", file=sys.stderr)
            return 1

    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or str(exc)).strip()
        print(f"[ERROR] {detail}", file=sys.stderr)
        sys.exit(exc.returncode or 1)
