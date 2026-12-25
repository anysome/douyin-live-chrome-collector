# 委派任务模板卷

每个子任务恰用一个模板，**占位符填完才许发**。派遣门、所有权、回传上限在 [delegation.md](delegation.md)，不要复制进临时提示词。

## 1. 搜索 / 探索（只读）

定位事实、符号、调用方、契约、仓库所有权。

```text
Role label: explorer
Goal: 找到 <具体事实>，供根决策 <什么决定>。
Repository root: <git rev-parse 验证过的绝对根，或非 Git 路径>
Owned files: <目录/文件>；只读
Inputs: <符号/路由/字段/报错文本及其源路径>
Constraints: 候选上限 <N>；排除 <生成物/vendor/其他根>；禁编辑、安装、提交、外发
Question: <一个可回答的问题>
Evidence order: 源码/配置/lockfile → 测试 → 文档 → 历史
Stop when: <事实已证明> 或 <N 个候选穷尽>
Acceptance:
  - 每个结论引 file:line；
  - 报告仓库根；
  - 目标缺失就报缺失，不推断；
  - 矛盾来源两个都报。
Return: Conclusion, Findings, Changed=none, Validation, Unverified, Artifact.
Secrets: none；敏感输入一律 [REDACTED]
```

- ✓ 「在已验证的前端根内找 `playbackSources` 的全部消费者，上限 20 文件，逐个引路由/组件，得到完整清单即停」
- ✗ 「探索一下项目，告诉我相关的东西」——无决策、无边界、无停止条件、无证据契约

## 2. 实现

范围与所有权已知后的一个有界行为变更。

```text
Role label: implementer
Goal: 把 <当前可观察行为> 改为 <目标行为>。
Repository root: <已验证绝对根>
Owned files: <精确文件/glob>；不写其他
Reproduction: <当前会失败的命令/UI/API 步骤>
Expected result: <可观察的值/状态/状态转换>
Inputs: <源码/规格/测试路径>
Impact inventory to inspect:
  - 调用方/生产者；
  - API 或持久化契约；
  - 前端/后端消费者；
  - 文档/配置；
  - 测试与仓库指针。
Constraints: 保持 <不变量>；排除 <范围>；保护脏文件
Implementation boundary: 未授权不加新依赖/公共 API/schema
Tests required:
  - 快乐路径: <用例>；
  - 边界: <用例>；
  - 错误路径: <用例>；
  - 状态转换: <用例，或 N/A + 理由>。
Acceptance:
  - 原始复现现在通过；
  - 窄门禁与所属模块门禁 exit 0；
  - diff 只含所属行为；
  - 公共行为变了则文档同步；
  - 不可得的运行时/硬件保持 [unverified]。
Git: <none | 已授权 commit>；push 仅显式授权时
Return: Conclusion, file:line 摘要, Changed, Validation, Unverified, Artifact.
Secrets: none；敏感输入一律 [REDACTED]
```

- ✓ 「修复空告警集合：API 返回 `[]`，排查全部列表端点与前端消费者；测空/非空/错误/刷新转换」
- ✗ 「把告警页修一下」+ 单组件编辑，无 API 契约与空态检查

## 3. 重构

仅当结构问题**已被证明**且行为不变量已点名。

```text
Role label: implementer
Goal: 消除 <耦合/复杂度/重复>，保持 <不变量>。
Repository root: <已验证绝对根>
Owned files: <精确文件/glob>
Inputs: <源码/规格/测试路径与基线证据>
Constraints: 保持兼容性选择；禁无关清理、投机抽象、加依赖、越界写
Problem evidence: <度量/调用图/重复/file:line>
Baseline gate: <命令及当前 exit 0 结果>
Public compatibility: <保持 | 显式授权的变更>
Behavior invariants:
  1. <输入 → 输出/状态>；
  2. <错误语义>；
  3. <性能/并发/生命周期>。
Structural target: <新边界与依赖方向>
Wave 1: 仅行为中性的结构调整；验证并报告
Wave 2: 已授权的行为变更（如有）；单独验证
Acceptance:
  - 基线与新聚焦测试通过；
  - 公共面 diff 与兼容性选择一致；
  - 复杂度/重复/耦合证据可测量地改善；
  - 生成文件零手改；
  - 文档与调用点匹配最终结构。
Git: 授权提交时，结构与行为分开提交
Return: Conclusion, 前后证据, Changed, Validation, Unverified.
Secrets: none；敏感输入一律 [REDACTED]
```

- ✓ 「把厂商特定推理挪进既有 adapter 边界，保持通用流 API，先证全部 adapter 测试仍绿再加新行为」
- ✗ 因为「看起来更干净」就把长文件拆成一堆包——无耦合度量、无不变量清单、无绿色基线

## 4. 调研 / 决策支持（只读，除非分配了 artifact 路径）

答案不完全在仓库内的当前技术决策。

```text
Role label: explorer
Goal: 为 <具体项目结果> 推荐 <A/B/C>。
Repository root: <已验证绝对根，或非 Git 路径>
Owned files: <仅分配的 artifact 路径，或 none>；全部来源只读
Inputs: <约束答案的已验证源码/配置>
Constraints: 只用一手来源；禁改代码、禁编造基准值
Decision: <确切选择与决策期限>
Current facts: <仅本地观察到的事实>
Unknowns: <需外部一手来源的问题>
Freshness date: <YYYY-MM-DD>
Source policy: 官方文档/规格/论文优先；禁无来源的转述
Comparison criteria with weights:
  - 正确性/契合: <权重>；
  - 运维复杂度: <权重>；
  - 性能/成本: <权重>；
  - 迁移/兼容: <权重>；
  - 安全/维护: <权重>。
Acceptance:
  - 带证据链接的选项表；
  - 一个推荐 + 被拒选项；
  - 假设与 [unverified] 缺口；
  - 迁移与验收检查。
Artifact: <分配的报告路径，或 none>
Return: 推荐, 决定性证据, Unverified, Artifact.
Secrets: none；敏感输入一律 [REDACTED]
```

权重合计必须 = 100。别机器的基准是背景，不是本系统的预测。

- ✓ 「对比两种 GStreamer 控制策略 vs 当前重建生命周期：正确性 35 / 运行中断 25 / 复杂度 20 / 扩展性 15 / 安全 5，推荐一个」
- ✗ 搜「best GStreamer settings」然后返回热门默认值，不对齐编解码器/硬件/生命周期/项目约束

## 5. 评审 / 对抗验证（新语境，只读）

```text
Role label: reviewer
Goal: 对照 <预期行为>，在 <评审目标> 中找可行动缺陷。
Repository root: <每个已验证绝对根>
Owned files: <评审目标>；只读
Inputs: <diff/commit/文件/artifact，源码/规格/测试>
Constraints: 禁编辑；拒绝纯偏好或不可达假想问题
Review target: <diff/commit/文件/artifact>
Intended behavior: <验收契约>
Baseline/reference: <源码/规格/测试>
Review prisms:
  1. 正确性与状态转换；
  2. 回归与兼容性；
  3. 安全与敏感数据；
  4. 并发/性能/资源生命周期；
  5. 跨仓库/API/UI/文档一致性；
  6. 测试可信度与死引用。
Finding standard:
  - 严重度: blocker/high/medium/low；
  - 证据: file:line + 具体失败场景；
  - 后果: 用户/数据/运行时影响；
  - 修复方向: 最小可辩护的修正。
Reject as finding: 无后果的风格偏好、无可达路径的假想、仅基于过期文档的断言。
Acceptance:
  - 检查每个变更文件与引用目标；
  - 验证路径/工具/skill/agent 引用；
  - 跑允许的只读检查；
  - 无发现就精确写 "no findings"，再列残余测试缺口。
Return: findings 在前，然后 Validation, Unverified, Artifact.
Secrets: none；敏感输入一律 [REDACTED]
```

- ✓ 「评审新规则系统：冲突命令、缺失路径、弱模型歧义、无依据的环境断言；验证每个引用并引精确行号」
- ✗ 总结一下改了什么、夸夸结构，略过失败场景与缺失的测试证据

## 模板完整性检查

发派前，出现任一情况即拒发：占位符残留、所属路径未解析、验收无可执行/可观察检查、提示词含裸密钥。被拒模板由根修复；**子代理不猜**。
