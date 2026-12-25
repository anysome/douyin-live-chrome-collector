#!/usr/bin/env python3
from __future__ import annotations

import argparse
import re
import sys


SEMVER_RE = re.compile(r"^(?P<prefix>v?)(?P<major>\d+)\.(?P<minor>\d+)\.(?P<patch>\d+)$")


def bump_tag(current: str | None, bump: str, prefix: str) -> str:
    if not current:
        if bump == "major":
            return f"{prefix}1.0.0"
        if bump == "minor":
            return f"{prefix}0.1.0"
        return f"{prefix}0.0.1"

    match = SEMVER_RE.match(current)
    if not match:
        raise SystemExit(f"unsupported semver tag: {current}")

    detected_prefix = match.group("prefix") or prefix
    major = int(match.group("major"))
    minor = int(match.group("minor"))
    patch = int(match.group("patch"))

    if bump == "major":
        major += 1
        minor = 0
        patch = 0
    elif bump == "minor":
        minor += 1
        patch = 0
    elif bump == "patch":
        patch += 1
    else:
        raise SystemExit(f"unsupported bump kind: {bump}")

    return f"{detected_prefix}{major}.{minor}.{patch}"


def main() -> int:
    parser = argparse.ArgumentParser(description="Compute the next semantic version tag.")
    parser.add_argument("--current", help="current tag such as v1.2.3")
    parser.add_argument("--bump", required=True, choices=["patch", "minor", "major"])
    parser.add_argument("--prefix", default="v", help="prefix when no current tag exists")
    args = parser.parse_args()

    print(bump_tag(args.current, args.bump, args.prefix))
    return 0


if __name__ == "__main__":
    sys.exit(main())
