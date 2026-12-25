#!/usr/bin/env python3
"""拉取 GitHub PR 元数据与 diff，并保存到本地目录。"""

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
        description="Fetch GitHub PR metadata and diff files into a local directory."
    )
    parser.add_argument("repo", help="GitHub repository in owner/repo format")
    parser.add_argument("output_dir", help="Directory where PR metadata and diffs are saved")
    parser.add_argument(
        "--state",
        default="open",
        choices=["open", "closed", "all"],
        help="PR state filter when --numbers is not provided",
    )
    parser.add_argument(
        "--numbers",
        help="Comma-separated PR numbers to fetch explicitly, e.g. 12,48,101",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=0,
        help="Maximum number of PRs to fetch when listing PRs; 0 means no limit",
    )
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
        url, headers=build_headers(token_env, "application/vnd.github+json")
    )
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def http_get_text(url: str, token_env: str) -> str:
    """获取文本响应。"""
    req = urllib.request.Request(url, headers=build_headers(token_env, "*/*"))
    with urllib.request.urlopen(req, timeout=60) as response:
        return response.read().decode("utf-8")


def fetch_list(repo: str, state: str, limit: int, token_env: str) -> list[dict[str, Any]]:
    """按状态分页拉取 PR 列表。"""
    pulls: list[dict[str, Any]] = []
    page = 1
    while True:
        query = urllib.parse.urlencode({"state": state, "per_page": 100, "page": page})
        url = f"https://api.github.com/repos/{repo}/pulls?{query}"
        batch = http_get_json(url, token_env)
        if not batch:
            break
        pulls.extend(batch)
        if limit and len(pulls) >= limit:
            return pulls[:limit]
        page += 1
    return pulls


def fetch_numbers(repo: str, numbers: list[int], token_env: str) -> list[dict[str, Any]]:
    """按编号逐个拉取 PR。"""
    pulls: list[dict[str, Any]] = []
    for number in numbers:
        url = f"https://api.github.com/repos/{repo}/pulls/{number}"
        pulls.append(http_get_json(url, token_env))
    return pulls


def write_summary(output_dir: Path, repo: str, pulls: list[dict[str, Any]]) -> None:
    """写出便于人工审阅的 Markdown 摘要。"""
    lines = [
        f"# {repo} pull request bundle",
        "",
        f"Generated at: `{time.strftime('%Y-%m-%d %H:%M:%S %Z')}`",
        f"Output directory: `{output_dir}`",
        "",
        f"Fetched PR count: {len(pulls)}",
        "",
    ]
    if not pulls:
        lines.append("No pull requests matched the requested scope.")
    for pr in pulls:
        number = pr["number"]
        lines.extend(
            [
                f"- PR #{number}: {pr['title']}",
                f"  - State: {pr['state']}",
                f"  - Updated: {pr['updated_at']}",
                f"  - URL: {pr['html_url']}",
                f"  - Additions/Deletions: +{pr.get('additions', 0)} / -{pr.get('deletions', 0)}",
                f"  - Files: {pr.get('changed_files', 0)}",
                f"  - Metadata: `pr-{number}.json`",
                f"  - Diff: `pr-{number}.diff`",
            ]
        )
    (output_dir / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def validate_repo_slug(repo: str) -> str:
    """校验并标准化 owner/repo 仓库标识。"""
    normalized = repo.strip().strip("/")
    parts = [item for item in normalized.split("/") if item]
    if len(parts) != 2:
        raise ValueError("repo must be in owner/repo format")
    return "/".join(parts)


def validate_github_url(raw_url: str) -> str:
    """限制请求只能发往 GitHub 官方域名。"""
    parsed = urllib.parse.urlparse(raw_url)
    if parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS:
        raise ValueError("URL must point to an allowed GitHub host over https")
    return raw_url


def main() -> int:
    """执行 PR bundle 拉取流程。"""
    cli = parse_args()
    try:
        repo = validate_repo_slug(cli.repo)
    except ValueError as exc:
        print(f"Invalid repository: {exc}", file=sys.stderr)
        return 1

    output_dir = Path(cli.output_dir).expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    try:
        if cli.numbers:
            numbers = [int(item.strip()) for item in cli.numbers.split(",") if item.strip()]
            pulls = fetch_numbers(repo, numbers, cli.token_env)
        else:
            pulls = fetch_list(repo, cli.state, cli.limit, cli.token_env)
    except urllib.error.HTTPError as exc:
        message = exc.read().decode("utf-8", errors="replace")
        print(f"GitHub API request failed: {exc.code} {exc.reason}\n{message}", file=sys.stderr)
        return 1
    except urllib.error.URLError as exc:
        print(f"Network error: {exc}", file=sys.stderr)
        return 1

    index: list[dict[str, Any]] = []
    for pr in pulls:
        number = pr["number"]
        metadata_path = output_dir / f"pr-{number}.json"
        diff_path = output_dir / f"pr-{number}.diff"
        metadata_path.write_text(json.dumps(pr, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        try:
            diff_url = validate_github_url(pr["diff_url"])
            diff_text = http_get_text(diff_url, cli.token_env)
        except urllib.error.HTTPError as exc:
            message = exc.read().decode("utf-8", errors="replace")
            print(f"Failed to fetch diff for PR #{number}: {exc.code} {exc.reason}\n{message}", file=sys.stderr)
            return 1
        except ValueError as exc:
            print(f"Failed to fetch diff for PR #{number}: {exc}", file=sys.stderr)
            return 1
        diff_path.write_text(diff_text, encoding="utf-8")
        index.append(
            {
                "number": number,
                "title": pr["title"],
                "state": pr["state"],
                "html_url": pr["html_url"],
                "updated_at": pr["updated_at"],
                "metadata_file": metadata_path.name,
                "diff_file": diff_path.name,
            }
        )

    (output_dir / "index.json").write_text(
        json.dumps({"repo": repo, "count": len(index), "pulls": index}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    write_summary(output_dir, repo, pulls)
    print(f"Saved {len(pulls)} pull requests to {output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
