# fresh-eyes 验收报告 — {{TITLE}}

> 验收时间: {{DATE}} CST | 验收者形态: [independent-agent / same-ai-checklist]
> 输入白名单：pack 十件文件 + 仓库事实核对；不携带规划过程上下文（协议见 references/review-protocol.md）。

## 验收摘要（12 维）

| # | 维度 | 结果 | 证据 / 说明 |
|---|------|------|-------------|
| 1 | 完整性 | [PASS / WARN / BLOCK] | [每个 Epic 有对应任务？证据坐标] |
| 2 | 粒度合理性 | [PASS / WARN / BLOCK] | [无巨无霸任务？] |
| 3 | 依赖关系 | [PASS / WARN / BLOCK] | [`task_progress.py deps` 无环？] |
| 4 | 泳道分配 | [PASS / WARN / BLOCK] | [角色真实、lean-team 显式记录？] |
| 5 | 写域冲突 | [PASS / WARN / BLOCK] | [并行任务可写边界不相交？] |
| 6 | 风险覆盖 | [PASS / WARN / BLOCK] | [每卡有备选策略？] |
| 7 | 验收可执行性 | [PASS / WARN / BLOCK] | [验收命令具体、期望结果有口径？] |
| 8 | 目标可追溯 | [PASS / WARN / BLOCK] | [追溯矩阵覆盖全部成功指标？] |
| 9 | 风险闸门 | [PASS / WARN / BLOCK] | [高风险任务标注等级并声明人工闸门？] |
| 10 | 模板残留 | [PASS / WARN / BLOCK] | [无 TODO/必填占位、无未转正〔推测〕？] |
| 11 | 推测呈批完整性 | [PASS / WARN / BLOCK] | [定稿呈批已发生、蓝图推测标记清零？] |
| 12 | 事实一致性 | [PASS / WARN / BLOCK] | [技术栈/验收命令与仓库一致？核对方式] |

## 逐项审核

<!-- 按 CARDS.md 实际任务列表逐项填写，不硬编码任务数量 -->
> 填写规范：进入 Phase 3 / wave-closeout 前，必须把占位枚举替换为单一结果（PASS / WARN / BLOCK）；
> 若该行仍是 `BLOCK`，请在同一行补充处置状态，未解决的问题不得进入执行收口。

### {{PREFIX}}-001: [TODO: 任务名]
[PASS / WARN / BLOCK] — [简要说明 + 证据坐标（文件:行号）]

<!-- 更多任务在此追加 -->

## 需要用户确认的事项

- [ ] AI 推测清单已逐条呈批（蓝图定稿 gate），无未批推测残留
- [ ] WARN 级发现已知悉（验收者无权撤销 WARN，由用户决定是否接受）
- [ ] 任务优先级与泳道分配认可

## 整体评估

[PASS — 可以进入执行] / [WARN — 附条件通过，请注意上述标记项] / [BLOCK — 需重新规划后再提交验收]

## 终验记录（Phase 4 追加）

> 执行完成后按 fresh-eyes 口径追加：蓝图成功指标逐条 → 达成（证据坐标）/ 未达成（原因）/ 部分达成（差距）。

---

> 验收者: [independent-agent / same-ai-checklist] | 下一步: 用户确认后进入 Phase 3 执行
