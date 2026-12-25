---
name: verifying-modules
description: "Scans directory structure, detects missing documentation, and verifies code-doc synchronization. Use when checking module completeness, README presence, or DESIGN.md alignment. Automatically triggered after creating new modules."
argument-hint: "<模块路径>"
allowed-tools: Bash, Read, Glob
---

以下所有步骤一气呵成，不要在步骤间停顿等待用户输入：

1. 读取规范：~/.claude/skills/verifying-modules/SKILL.md
2. 执行命令：`node ~/.claude/skills/run_skill.js verifying-modules $ARGUMENTS`
3. 按规范分析输出，完成后续动作

全程不要停顿，不要询问是否继续。
