#!/usr/bin/env python3
"""拉取 GitHub compare 范围的元数据与 diff，并保存到本地目录。"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any


API_VERSION = "2022-11-28"
USER_AGENT = "codex-git-github-upstream-upgrade"
ALLOWED_HOSTS = {"api.github.com", "github.com", "patch-diff.githubusercontent.com"}


def parse_args() -> argparse.Namespace:
    """解析 CLI 参数。"""
    parser = argparse.ArgumentParser(
        description="Fetch GitHub compare metadata and raw diff files into a local directory."
    )
    parser.add_argument("repo", help="GitHub repository in owner/repo format")
    parser.add_argument(
        "compare",
        help="GitHub compare spec such as main...feature, v1.0.0...v1.1.0, or main...fork:branch",
    )
    parser.add_argument("output_dir", help="Directory where compare metadata and diff are saved")
    parser.add_argument(
        "--token-env",
        default="GITHUB_TOKEN",
        help="Environment variable that stores a GitHub token",
    )
    return parser.parse_args()


def build_headers(token_env: str, accept: str) -> dict[str, str]:
    """构造 GitHub 请求头，并在存在时附带 token。"""
    headers = {
        "Accept": accept,
        "User-Agent": USER_AGENT,
        "X-GitHub-Api-Version": API_VERSION,
    }
    token = os.getenv(token_env, "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def http_get_json(url: str, token_env: str) -> Any:
    """获取 JSON 响应。"""
    req = urllib.request.Request(
        url,
        headers=build_headers(token_env, "application/vnd.github+json"),
    )
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def http_get_text(url: str, token_env: str) -> str:
    """获取文本响应。"""
    req = urllib.request.Request(url, headers=build_headers(token_env, "*/*"))
    with urllib.request.urlopen(req, timeout=60) as response:
        return response.read().decode("utf-8")


def validate_repo_slug(repo: str) -> str:
    """校验并标准化 owner/repo 仓库标识。"""
    normalized = repo.strip().strip("/")
    parts = [item for item in normalized.split("/") if item]
    if len(parts) != 2:
        raise ValueError("repo must be in owner/repo format")
    return "/".join(parts)


def validate_compare_spec(compare: str) -> str:
    """校验 compare 语法至少包含 base...head。"""
    normalized = compare.strip().strip("/")
    if "..." not in normalized:
        raise ValueError("compare spec must contain '...'")
    base, head = normalized.split("...", 1)
    if not base or not head:
        raise ValueError("compare spec must include both base and head")
    return normalized


def validate_github_url(raw_url: str) -> str:
    """限制请求只能发往 GitHub 官方域名。"""
    parsed = urllib.parse.urlparse(raw_url)
    if parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS:
        raise ValueError("URL must point to an allowed GitHub host over https")
    return raw_url


def write_summary(output_dir: Path, repo: str, compare: str, payload: dict[str, Any]) -> None:
    """写出便于人工审阅的 Markdown 摘要。"""
    files = payload.get("files", [])
    commits = payload.get("commits", [])
    lines = [
        f"# {repo} compare bundle",
        "",
        f"Generated at: `{time.strftime('%Y-%m-%d %H:%M:%S %Z')}`",
        f"Output directory: `{output_dir}`",
        f"Compare spec: `{compare}`",
        f"Status: `{payload.get('status', 'unknown')}`",
        f"Ahead / Behind: `{payload.get('ahead_by', 0)} / {payload.get('behind_by', 0)}`",
        f"Total commits: {payload.get('total_commits', len(commits))}",
        f"Changed files: {len(files)}",
        "",
        f"HTML URL: {payload.get('html_url', '')}",
        "",
    ]
    if commits:
        lines.append("## Commits")
        lines.append("")
        for commit in commits:
            sha = commit.get("sha", "")[:12]
            message = commit.get("commit", {}).get("message", "").splitlines()[0]
            author = commit.get("commit", {}).get("author", {}).get("name", "unknown")
            lines.append(f"- `{sha}` {message} ({author})")
        lines.append("")
    if files:
        lines.append("## Files")
        lines.append("")
        for changed in files:
            filename = changed.get("filename", "")
            status = changed.get("status", "unknown")
            additions = changed.get("additions", 0)
            deletions = changed.get("deletions", 0)
            lines.append(f"- `{filename}` [{status}] +{additions} / -{deletions}")
    else:
        lines.append("No changed files were returned for this compare range.")
    (output_dir / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    """执行 compare bundle 拉取流程。"""
    cli = parse_args()
    try:
        repo = validate_repo_slug(cli.repo)
        compare = validate_compare_spec(cli.compare)
    except ValueError as exc:
        print(f"Invalid input: {exc}", file=sys.stderr)
        return 1

    output_dir = Path(cli.output_dir).expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    compare_url = (
        f"https://api.github.com/repos/{repo}/compare/"
        f"{urllib.parse.quote(compare, safe=':.')}"
    )
    try:
        payload = http_get_json(compare_url, cli.token_env)
        diff_url = payload.get("diff_url")
        if not diff_url:
            print("Compare API response does not include a diff_url", file=sys.stderr)
            return 1
        diff_text = http_get_text(validate_github_url(diff_url), cli.token_env)
    except urllib.error.HTTPError as exc:
        message = exc.read().decode("utf-8", errors="replace")
        print(f"GitHub API request failed: {exc.code} {exc.reason}\n{message}", file=sys.stderr)
        return 1
    except urllib.error.URLError as exc:
        print(f"Network error: {exc}", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"Invalid compare diff URL: {exc}", file=sys.stderr)
        return 1

    compare_path = output_dir / "compare.json"
    diff_path = output_dir / "compare.diff"
    compare_path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    diff_path.write_text(diff_text, encoding="utf-8")
    write_summary(output_dir, repo, compare, payload)
    print(f"Saved compare bundle for {repo} {compare} to {output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
