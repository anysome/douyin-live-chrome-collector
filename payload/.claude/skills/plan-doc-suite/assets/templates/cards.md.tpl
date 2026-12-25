# {{TITLE}} 执行任务卡（{{PREFIX}}）

> 用途：把 [TASKS.md](./TASKS.md) 的总表转成可直接领取的执行卡。
> 规则：以对应蓝图为权威来源；本文件负责给出领取边界、交付物、验收口径与回滚约束。
> 填写纪律：方括号 TODO 占位给出的是填写规则不是示例答案；内容只能来自侦察/访谈/已呈批推测（见 references/style-adaptation.md）。

## 1. 使用方式

- 领取前先看依赖是否满足。
- 执行时只改当前卡允许的边界，不扩域。
- 如与蓝图细节冲突，以蓝图为准。
- 默认 preset：`{{PRESET}}`
- 默认 lane profile：`{{LANE_PROFILE}}`

## 2. 任务卡

### {{PREFIX}}-001 [TODO: 任务名]

- 状态：`TODO`
- 执行模式：`single-worktree`
- 代理策略：`direct`
- 分支 / Worktree：[TODO: `single-worktree` 或 `./.worktree/<task-id>`]
- 权威补充文书：[TODO: 复杂度=L 或涉及 contract freeze / baseline / cutover 时声明 companion 文书，否则写「无」]
- Manifest / 所有权映射：`{{MANIFEST_REF}}`
- Merge Gate：[TODO]
- 依赖：[TODO: 前置任务 ID，无依赖写「无」]
- 交付：[TODO]
- 可写边界：[TODO: 本卡允许修改的文件/目录，并行任务间不得相交]
- 执行重点：[TODO]
- **备选策略 A**：[TODO: 主策略失败时的替代路线，必填]
- **备选策略 B**：[TODO: 备选 A 也失败时的兜底路线；确无第二备选时写「无 — 依据：<原因>」]
- 风险等级：[TODO: 低 / 中 / 高；涉及 auth/权限/DB schema/生产变更必须标「高」]
- 人工闸门：[TODO: 高风险任务 mark-done 前需人工确认，记录 signoff]
- 验收：[TODO: 验收标准的业务描述]
- 验收命令：[TODO: 本仓库真实可执行的命令，来源=侦察 S2 工具链或访谈 D11 确认；DONE 前由 `task_progress.py verify` 实跑，禁止编造不存在的命令]
- 期望结果：[TODO: 机器判定口径，格式含「退出码 N」（缺省按 0 判定）；可附关键输出片段]
- 必要验证：[TODO: 验证负责人负责；须覆盖四象限——快乐路径 / 边界 / 错误处理 / 状态转换]
- 代码审查：[TODO: 代码审查人负责；PR / reviewer / maintainer signoff]
- 安全审查：[TODO: 安全审查人负责，涉及 auth/权限/trust boundary 时必选]
- 环境与发布影响：[TODO]
- 回滚：[TODO]
- 远程同步规则：[TODO: 任务完成后必须有本地原子 commit；若需 remote review/CI，需 push，无法 push 时记录 `push blocked` 与 commit hash]
- 审计留痕：[TODO: commit / PR / 验证记录；证据路径 repo-relative，默认 `{{DEFAULT_RUNTIME_EVIDENCE_ROOT}}`]
- 职责泳道：
  - 架构审查人：[TODO: 涉及架构/数据流变更时必填，否则写「N/A — 依据：<蓝图结论>」]
  - 验证负责人：[TODO: 真实存在的角色，lean-team 一人多职显式记录]
  - 代码审查人：[TODO]
  - 安全审查人：[TODO: 按蓝图 §9 风险面决定，无则写「N/A — 依据：<蓝图结论>」]
  - 发布负责人：[TODO: 蓝图 §9 有发布面才需要，无则写「N/A — 依据：<蓝图结论>」]
  - 文档负责人：[TODO: 有文档交付物时必填，否则写「N/A — 依据：<蓝图结论>」]
