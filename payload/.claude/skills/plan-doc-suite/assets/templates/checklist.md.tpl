# {{TITLE}} 发布检查清单

> 用途：把蓝图、排期、任务卡中的 Gate 与发布条件收敛成可逐项勾选的检查单。
> 规则：本清单不替代 [SCHEDULE.md](./SCHEDULE.md) 与 [CARDS.md](./CARDS.md)，只负责在切流或发布前做最终人工复核。
> Gate 结构：从 SCHEDULE.md 的实际 Gate 继承（一个 Gate 一节），禁止套用与本项目排期无关的 Gate 命名。
> **N/A 模式**：蓝图 §9 判定无部署/割接动作时，本文件仍然保留，逐节写 `N/A — 依据：<访谈结论原文>`；
> 禁止留空、禁止删除文件、禁止只写 N/A 不带依据（validate 自 wave-closeout 起检查）。
> 小团队可合并 QA / Security / Ops / Release 职责，但必须写明由谁承担。

## 1. Gate: [TODO: 从 SCHEDULE.md 继承 Gate 名]

- [ ] [TODO: 本 Gate 的就绪条件，逐项可勾选]

<!-- SCHEDULE.md 有几个 Gate 就写几节，在此追加 -->

## 2. 基础设施与安全检查

- [ ] [TODO: 来源=蓝图 §9 生产约束；无则整节 N/A — 依据：<访谈结论>]

## 3. 观测与告警检查

- [ ] [TODO: 来源=蓝图 §9 / SCHEDULE.md 可观测性一节；无则 N/A — 依据：<访谈结论>]

## 4. 验证与演练检查

- [ ] [TODO: 全量验证已跑绿——命令与判定口径来自任务卡「验收命令」，禁止引用本仓库不存在的验证设施]
- [ ] [TODO: CI 可用时 CI 已绿；CI 不可用时已记录替代的本地验证命令与结果（repo-relative 证据路径）]

## 5. 并发分支与 Worktree 收口检查

- [ ] [TODO: lane 分支已过 merge gate、临时 worktree 已收口]
- [ ] [TODO: 最近一次波次收口 commit 已 push；若无 remote 或 push 受阻，已记录 `push blocked`、本地 commit hash 与阻塞原因]

## 6. 发布决策

- [ ] [TODO: 使用真实存在的具名 owner 做 GO / NO-GO；一人兼多岗时明确记录]
- [ ] [TODO: 若 `PLAN_DOC_SUITE_REVIEW_MODE=human`，记录最终 human reviewer / signoff owner、时间戳与 repo-relative evidence path]
