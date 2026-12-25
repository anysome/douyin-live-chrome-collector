---
name: generating-docs
description: "Generates README.md and DESIGN.md scaffolds by analyzing module structure. Use when creating documentation templates for new modules. Automatically triggered at module creation."
argument-hint: "<模块路径> [--force]"
allowed-tools: Bash, Read, Write, Glob
---

以下所有步骤一气呵成，不要在步骤间停顿等待用户输入：

1. 读取规范：~/.claude/skills/generating-docs/SKILL.md
2. 执行命令：`node ~/.claude/skills/run_skill.js generating-docs $ARGUMENTS`
3. 按规范分析输出，完成后续动作

全程不要停顿，不要询问是否继续。
