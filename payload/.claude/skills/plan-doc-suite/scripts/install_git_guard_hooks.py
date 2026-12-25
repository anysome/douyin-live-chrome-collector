#!/usr/bin/env python3
"""Install a pre-push git guard hook that blocks force / protected-branch pushes.

设计目标（对齐「后台静默流水线不被卡死」）：
- 只在**危险 push** 上 exit=1：force / non-fast-forward、删除远程分支、直推受保护分支。
- 正常 push（到任务/波次分支、快进更新）**静默放行**，零摩擦。
- 提供流水线逃生阀：环境变量 PLAN_DOC_SUITE_ALLOW_PROTECTED_PUSH=1 时整体放行。
- 定位是「纵深防御的一层」，可被 `git push --no-verify` 绕过；不是铁闸。
  其余 reset --hard / checkout 他人文件等无原生 hook 的红线，仍由 SKILL 规范约束。
"""

from __future__ import annotations

import argparse
import os
import stat
import subprocess
import sys
from pathlib import Path

# 与 git_task_checkpoint.py 保持一致的默认受保护分支集合
DEFAULT_PROTECTED_BRANCHES = ("main", "master", "release", "develop")
ALLOW_PROTECTED_PUSH_ENV = "PLAN_DOC_SUITE_ALLOW_PROTECTED_PUSH"
HOOK_MARKER = "# plan-doc-suite:git-guard"


def run_command(cmd: list[str], cwd: Path, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd, check=check, text=True, capture_output=True)


def git(repo_root: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return run_command(["git", *args], cwd=repo_root, check=check)


def repo_root_for(path: Path) -> Path:
    target = path.parent if path.is_file() else path
    result = git(target, "rev-parse", "--show-toplevel")
    return Path(result.stdout.strip()).resolve()


def hooks_dir_for(repo_root: Path) -> Path:
    """返回 git hooks 目录，尊重 core.hooksPath 配置（若有）。"""
    result = git(repo_root, "rev-parse", "--git-path", "hooks")
    hooks = Path(result.stdout.strip())
    if not hooks.is_absolute():
        hooks = repo_root / hooks
    return hooks.resolve()


def render_pre_push_hook(
    protected: tuple[str, ...],
    trunk: str = "",
    push_gate: str = "branch",
) -> str:
    """生成 pre-push hook 脚本内容。

    protected 会被注入到 hook 的受保护分支列表。

    逃生阀 {ALLOW_PROTECTED_PUSH_ENV}=1 **只豁免「受保护分支/trunk 直推」这类
    可控放行**，绝不豁免 force/non-fast-forward、删远程分支——那两类会覆盖/抹掉
    他人已推送的提交，是「协作保护永不下线」的铁闸（H7 修复：逃生阀不再顶端整体放行）。

    trunk / push_gate：声明 trunk 后，该分支从「一刀切禁直推」变为
    「按 gate token 校验放行」——token 由 git_task_checkpoint.py 在
    wave-closeout 机器校验通过后签发，绑定 closeout commit 的 SHA。
    hook 作为 backstop：读 token，token.sha == 正在 push 的 local_sha 才放行；
    不等（收口后又追加了未验证 commit）或无 token → 拦下。
    """
    protected_line = " ".join(protected)
    return f"""#!/bin/sh
{HOOK_MARKER}
# 由 plan-doc-suite install_git_guard_hooks.py 生成。
# 拦危险 push：force/non-fast-forward、删远程分支、直推受保护分支/未过门禁的 trunk。
# 正常 push（任务/波次分支、快进更新）静默放行。
# 逃生阀 {ALLOW_PROTECTED_PUSH_ENV}=1 只豁免「受保护分支/trunk 直推」，
#   不豁免 force/删分支（协作保护永不下线）。可被 `git push --no-verify` 绕过——纵深防御一层。

z40=0000000000000000000000000000000000000000
PROTECTED="{protected_line}"
TRUNK="{trunk}"
PUSH_GATE="{push_gate}"
ALLOW_PROTECTED="${{{ALLOW_PROTECTED_PUSH_ENV}}}"
GIT_DIR=$(git rev-parse --git-dir 2>/dev/null)
TOKEN_FILE="$GIT_DIR/plan-doc-suite/push-gate-token.json"

# 读 gate token 里的 sha 字段（token 由 checkpoint 脚本在 wave-closeout 校验通过后签发）
token_sha() {{
    [ -f "$TOKEN_FILE" ] || return 1
    sed -n 's/.*"sha"[[:space:]]*:[[:space:]]*"\\([0-9a-f]*\\)".*/\\1/p' "$TOKEN_FILE" | head -n1
}}

while read -r local_ref local_sha remote_ref remote_sha; do
    # 空行（无引用）跳过
    [ -z "$remote_ref" ] && continue
    branch=${{remote_ref#refs/heads/}}

    # === 协作保护（永不下线，逃生阀也不豁免）===
    # 删除远程分支（local sha 全零）→ 拦
    if [ "$local_sha" = "$z40" ]; then
        echo "[git-guard] 拒绝删除远程分支 '$branch'（可能误删他人在用的 lane）。协作保护不可用逃生阀绕过。" >&2
        exit 1
    fi

    # force / non-fast-forward（会覆盖远端已有提交）→ 拦
    if [ "$remote_sha" != "$z40" ]; then
        if ! git merge-base --is-ancestor "$remote_sha" "$local_sha" 2>/dev/null; then
            echo "[git-guard] 拒绝 non-fast-forward / force push 到 '$branch'（会覆盖他人已推送的提交）。协作保护不可用逃生阀绕过。" >&2
            echo "[git-guard] 请先 git fetch 并在新基线上重做。" >&2
            exit 1
        fi
    fi

    # === 落地放行（受逃生阀豁免）===
    # 逃生阀只在此处生效：豁免「受保护分支/trunk 直推」这类可控放行
    [ "$ALLOW_PROTECTED" = "1" ] && continue

    # trunk 分支：按 gate token 校验放行（非一刀切禁）
    if [ -n "$TRUNK" ] && [ "$branch" = "$TRUNK" ]; then
        if [ "$PUSH_GATE" = "off" ]; then
            continue
        fi
        tsha=$(token_sha)
        if [ -z "$tsha" ]; then
            echo "[git-guard] trunk '$branch' 直推被拦：未找到 push gate token（wave-closeout 校验未通过或未签发）。" >&2
            echo "[git-guard] 由 git_task_checkpoint.py 在 machine/ai 门禁校验通过后签发；确需直推：export {ALLOW_PROTECTED_PUSH_ENV}=1" >&2
            exit 1
        fi
        if [ "$tsha" != "$local_sha" ]; then
            echo "[git-guard] trunk '$branch' 直推被拦：token sha ($tsha) 与待推 commit ($local_sha) 不符——收口后又产生了未验证的新提交。" >&2
            echo "[git-guard] 请重新走波次收口做机器校验；确需直推：export {ALLOW_PROTECTED_PUSH_ENV}=1" >&2
            exit 1
        fi
        continue
    fi

    # 其余受保护分支（非 trunk）→ 禁直推
    for p in $PROTECTED; do
        if [ "$branch" = "$p" ]; then
            echo "[git-guard] 拒绝直推受保护分支 '$branch'。" >&2
            echo "[git-guard] 请推到任务/波次分支再走 PR 合并；确需直推：export {ALLOW_PROTECTED_PUSH_ENV}=1" >&2
            exit 1
        fi
    done
done

exit 0
"""


def resolve_protected(extra: list[str] | None) -> tuple[str, ...]:
    """合并默认受保护分支与用户追加项，去重保序。"""
    merged = list(DEFAULT_PROTECTED_BRANCHES)
    for name in extra or []:
        cleaned = name.strip()
        if cleaned and cleaned not in merged:
            merged.append(cleaned)
    return tuple(merged)


def existing_hook_conflict(hook_path: Path) -> bool:
    """返回 True 表示目标位置已有非本工具生成的 hook（需 --force 才覆盖）。"""
    if not hook_path.exists():
        return False
    try:
        return HOOK_MARKER not in hook_path.read_text(encoding="utf-8")
    except OSError:
        return True


def install_hook(
    repo_root: Path,
    protected: tuple[str, ...],
    force: bool,
    trunk: str = "",
    push_gate: str = "branch",
) -> Path:
    hooks_dir = hooks_dir_for(repo_root)
    hooks_dir.mkdir(parents=True, exist_ok=True)
    hook_path = hooks_dir / "pre-push"

    if existing_hook_conflict(hook_path) and not force:
        raise FileExistsError(
            f"{hook_path} 已存在且非本工具生成；用 --force 覆盖，或先手动合并"
        )

    hook_path.write_text(render_pre_push_hook(protected, trunk, push_gate), encoding="utf-8")
    mode = hook_path.stat().st_mode
    hook_path.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return hook_path


def uninstall_hook(repo_root: Path) -> Path | None:
    """仅移除本工具生成的 pre-push hook；他人 hook 原样保留。"""
    hook_path = hooks_dir_for(repo_root) / "pre-push"
    if not hook_path.exists():
        return None
    if existing_hook_conflict(hook_path):
        raise RuntimeError(f"{hook_path} 非本工具生成，拒绝卸载；请手动处理")
    hook_path.unlink()
    return hook_path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Install a pre-push git guard hook (blocks force / protected-branch pushes)"
    )
    parser.add_argument("--repo", default=".", help="Any path inside the target Git repository")
    parser.add_argument(
        "--protected-branch",
        dest="protected_branches",
        action="append",
        default=[],
        help="追加受保护分支（可重复）；默认已含 main/master/release/develop",
    )
    parser.add_argument("--force", action="store_true", help="覆盖已存在的 pre-push hook")
    parser.add_argument("--uninstall", action="store_true", help="卸载本工具生成的 pre-push hook")
    parser.add_argument(
        "--trunk-branch",
        default="",
        help="声明 trunk 分支（如 main）；声明后该分支从『禁直推』变为『按 push gate 校验 token 放行』",
    )
    parser.add_argument(
        "--push-gate",
        choices=("branch", "machine", "ai", "off"),
        default="branch",
        help="trunk 直推门禁模式：branch=禁直推(默认) / machine=校验 gate token / ai=同 machine / off=放行",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        repo_root = repo_root_for(Path(args.repo).resolve())
        if args.uninstall:
            removed = uninstall_hook(repo_root)
            if removed is None:
                print("[OK] 未发现 pre-push hook，无需卸载")
            else:
                print(f"[OK] 已卸载 git guard hook: {removed}")
            return 0

        protected = resolve_protected(args.protected_branches)
        trunk = args.trunk_branch.strip().lower()
        hook_path = install_hook(repo_root, protected, args.force, trunk, args.push_gate)
    except (RuntimeError, ValueError, FileExistsError, subprocess.CalledProcessError) as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    print(f"[OK] Installed git guard hook: {hook_path}")
    print(f"[OK] 受保护分支: {', '.join(protected)}")
    if trunk:
        print(f"[OK] Trunk 直推门禁: trunk='{trunk}' gate={args.push_gate}"
              + ("（校验 .git/plan-doc-suite/push-gate-token.json 的 sha 绑定）" if args.push_gate in ("machine", "ai") else ""))
    print(f"[OK] 流水线逃生阀: export {ALLOW_PROTECTED_PUSH_ENV}=1 可整体放行")
    print("[i] force/删分支在所有模式下永不下线；正常 push（任务/波次分支、快进更新）静默放行")
    return 0


if __name__ == "__main__":
    sys.exit(main())
