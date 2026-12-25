# {{TITLE}} 切流与回滚 Runbook

> 用途：把发布、切流、验证、回滚动作写成逐步执行清单，避免临场依赖口头记忆。
> 适用范围：[TODO: 来源=蓝图 §9 发布面结论]
> **N/A 模式**：蓝图 §9 判定无部署/割接动作时，本文件仍然保留，逐节写 `N/A — 依据：<访谈结论原文>`；
> 禁止留空、禁止删除文件、禁止只写 N/A 不带依据（validate 自 wave-closeout 起检查）。
> 小团队允许同一人承担多个角色，但必须写清楚"谁负责执行、谁负责复核、谁负责回滚拍板"。

## 1. 角色分工

| 角色 | 职责 |
| --- | --- |
| [TODO: 真实存在的角色，来源=访谈 D3] | [TODO] |

## 2. 切流前置条件

- [ ] [TODO: 来源=蓝图 §9 与 SCHEDULE.md 硬门禁]
- [ ] [TODO: 并发 lane 分支已通过 merge gate，临时 worktree 已按计划收口]
- [ ] [TODO: release artifacts / logs / evidence 已保存在 repo-relative 持久路径，不依赖 `/tmp`]
- [ ] [TODO: 最近一次波次收口 commit 已 push；若无法 push，已记录 `push blocked`、本地 commit hash 与阻塞原因]

## 3. 切流步骤

1. [TODO: 逐步命令级动作，每步给验证点]

## 4. 切流后 Smoke 清单

- [ ] [TODO: 命令来自本仓库真实验证设施（侦察 S2），禁止编造]

## 5. Hypercare 观察窗口

- 时间窗口：[TODO]
- 负责人：[TODO: 真实角色]
- 关键指标与告警：[TODO: 来源=蓝图 §2 成功指标与 §9 约束]
- 备注：[TODO: 小团队可采用 lightweight 值守，但需明确升级路径与回滚拍板人]

## 6. 回滚触发条件

- [TODO: 可判定的触发条件，不写模糊描述]

## 7. 回滚步骤

1. [TODO: 逐步命令级动作]

## 8. 切流成功判定

- [TODO: 来源=蓝图 §2 成功指标的发布期子集]

## 9. 留档要求

- [TODO: 保留 repo-relative 证据路径、验证命令、回滚记录与最终 GO / NO-GO 结论]
- [TODO: 若 `PLAN_DOC_SUITE_REVIEW_MODE=human`，保留最终 human reviewer / signoff owner、批准时间戳与签字证据路径]
