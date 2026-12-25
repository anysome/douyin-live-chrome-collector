---
name: git-mirror-release
description: "Mirror the current local git repository into a temporary clone of a target GitHub repository, then clean process documentation, repair documentation links, analyze reachable tags and public API changes, write a Chinese release summary, commit, tag, and push the target branch plus tags. Use when Codex is asked to do workflows like `$git-mirror-release https://github.com/owner/repo`, publish the current repo into another GitHub repo through a clean temporary clone, or force-update a release tag after release-fix commits."
argument-hint: "<target-github-url> [--source <path>] [--branch <branch>]"
allowed-tools: Bash, Read, Write, Glob, Grep
---

读取以下技能文档，根据内容为用户提供专业指导：

```
~/.claude/skills/git-mirror-release/SKILL.md
```
