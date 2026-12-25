# Plan Doc Suite 核心规范

## 1. 入口规则（无裁量）

本 skill 由**用户显式调用**（如 `/plan`）触发。触发即走全流程、产出固定十件 pack。

- AI 认为任务过小不值得规划时，只允许向用户建议「此任务可直接执行、不走规划」并等待用户裁决。
- 禁止接受调用后私自缩水：不生成某些文件、跳过访谈、合并阶段，均属违规。
- 「进不进本 skill」是用户的决定；「进来之后产出什么」没有决定——恒为十件。

---

## 2. 标准 Pack 结构（固定十件）

十件全部无条件生成，不随场景增减：

### 核心五件

| 文件                              | 职责                                           |
| --------------------------------- | ---------------------------------------------- |
| `<slug>_blueprint.md`             | 权威设计文档：判定结论、架构、职责边界、非目标 |
| `<slug>_tasks/SCHEDULE.md`        | 波次排期、时间窗口、泳道、Gate、关键路径       |
| `<slug>_tasks/CARDS.md`           | 单任务执行卡：交付物、可写边界、验收、审计留痕 |
| `<slug>_tasks/TASKS.md`           | 任务总表：Wave、依赖、状态、交付、追溯矩阵     |
| `<slug>_tasks/ownership-map.json` | task ↔ owner ↔ branch ↔ merge gate 映射        |

### 进度三件

| 文件                            | 职责                                    |
| ------------------------------- | --------------------------------------- |
| `<slug>_tasks/review-report.md` | fresh-eyes 验收报告 + 终验记录          |
| `<slug>_tasks/progress.md`      | 进度追踪表：状态、尝试次数、证据        |
| `<slug>_tasks/blocked-tasks.md` | 阻塞记录：尝试历史、解除条件            |

### 发布两件

| 文件                        | 职责                       |
| --------------------------- | -------------------------- |
| `<slug>_tasks/CHECKLIST.md` | Gate-by-gate 发布就绪检查  |
| `<slug>_tasks/RUNBOOK.md`   | 割接步骤、冒烟、回滚、值守 |

**N/A 模式**：访谈 D9 判定「无部署/割接动作」时，CHECKLIST/RUNBOOK 仍然生成，逐节写 `N/A — 依据：<访谈结论原文>`。禁止留空、禁止删除文件、禁止只写 `N/A` 不带依据（`validate_doc_pack.py` 自 wave-closeout 起检查依据存在）。「无风险」是一个被记录的判断，不是一次静默省略——事后复盘时，「当时判断过没有部署面」和「当时没人想过部署面」是两回事。

### 可选伴侣文档（不计入十件）

- `<slug>_tasks/TASK_COMPANION_TEMPLATE.md`：高复杂度任务的深度伴侣模板（`--with-task-companion-template` 显式生成）
- 按需 `*_CONTRACT_FREEZE.md` / `*_BASELINE.md` / `*_CUTOVER_ROLLBACK.md`（由任务卡「权威补充文书」字段显式声明才生成）

### 目录约定

```
docs/plans/<slug>_blueprint.md
docs/plans/<slug>_tasks/
    ├── SCHEDULE.md
    ├── CARDS.md
    ├── TASKS.md
    ├── ownership-map.json
    ├── review-report.md
    ├── progress.md
    ├── blocked-tasks.md
    ├── CHECKLIST.md
    └── RUNBOOK.md
```

---

## 3. 命名规则

- `slug`: 小写字母、数字、连字符，如 `user-auth-v2`
- `prefix`: 短大写前缀，如 `UA`、`PLN`、`API`（全 pack 统一）；**必须 ≥2 个大写字母**——单字母前缀会让 `validate` 与 `task_progress` 的任务 ID 正则（统一为 `[A-Z]{2,}-\d+`）静默漏检。`init_doc_pack.py` 已兜底补齐，手工指定 `--prefix` 时也须遵守
- `manifest_ref`: 默认 `./ownership-map.json`

---

## 4. 蓝图内容要求

蓝图 12 节与访谈必答域 D1–D12 一一对应（映射表见 SKILL.md Phase 0b；各域拿到判据见 `interview-protocol.md` §3）：

- 判定结论（结论优先）
- 需求来源、用户问题、业务目标（D1）
- 成功指标与测量计划（D2）
- 利益相关方与签核要求（D3）
- 当前态证据、可复用资产（D4，主要由侦察填充）
- 目标架构、职责边界、三层模型——业务/系统/技术（D5）
- 技术栈选型：存量确认 + 新增选型，每项标注理由与备选（D6；新增依赖必须用户点头）
- Epic/Phase 分解（D7）、非目标（D8）
- 生产约束与发布面（D9）、执行隔离与委派策略（D10）
- 验证策略与质量门槛（D11；门槛用项目自己的标准，禁止套模板默认值）
- 完成定义（D12）

**内容来源约束**：每条实质内容只能来自 `repo-verified` / `user-stated` / `ai-inferred` 三来源；`ai-inferred` 行内标 `〔推测〕`，定稿呈批后转正（规则见 `interview-protocol.md` §5–6）。

### 蓝图定稿 gate（第一道评审关）

- 蓝图写成后**必须呈报用户定稿（含 AI 推测清单逐条呈批），确认后才能进入任务拆解（Phase 1）**。
- 蓝图是整个规划的地基：技术栈或 Epic 有偏差会让后续拆解、排期全建在错误地基上，到规划验收（Phase 2.5）才发现则返工成本最大。此 gate 用最低成本锚定目标。
- 此 gate 是「目标对齐」而非「执行节奏」，**不受 `PLAN_DOC_SUITE_INTERACTIVE` 影响，始终暂停**——全自动 `/goal` 管线也须先有人拍板确认目标。
- 蓝图未确认前，不得生成 CARDS/TASKS/SCHEDULE。与 Phase 2.5「规划验收 gate」合为两道评审关，对应业界 SDLC 的需求/设计评审 + 计划评审。

---

## 5. 排期内容要求

- 排期假设、波次概览、角色泳道
- 周/阶段分解、关键路径、硬门禁
- 执行隔离与分支策略、委派与所有权策略
- Review/Approval 门禁、验证与环境门禁
- 可观测性与值守检查、风险缓冲、发布判定规则
- **不要虚构角色**：lean-team 一人多职时标注清楚，不编造缺失的 QA/Security/Ops

---

## 6. 任务卡内容要求

每张卡必须包含：

- 状态、依赖、交付物、执行焦点
- execution_mode、delegation_mode
- 分支/Worktree 方案、所有权映射引用
- Merge Gate、验收标准
- **验收命令**（本仓库真实可执行；来源 = Phase 0a 侦察的验证工具链或访谈确认）、**期望结果**（判定口径，如 `退出码 0`）——DONE 前由 `task_progress.py verify` 实跑比对
- **必要验证**（含验证负责人；须覆盖四象限：快乐路径 / 边界 / 错误处理 / 状态转换）、**代码审查证据**（含审查人）
- **风险等级**（低 / 中 / 高，涉及 auth/权限/DB schema/生产变更 → 高）、**人工闸门**（高风险任务 mark-done 前需人工签核）
- 环境/发布影响、回滚方案
- 审计留痕：checkpoint commit/PR 引用
- 可写边界（并行任务不相交）、备选策略（≥1 个用于阻塞恢复；A 必填，无第二备选时 B 写「无 — 依据：<原因>」）
- 职责泳道引用（验证负责人 / 安全审查人 / 发布负责人 / 文档负责人）

---

## 7. 任务总表内容要求

- Wave 概览表 + 按波次任务表
- 状态/执行模式/所有权映射/验证状态/依赖列
- **追溯矩阵**：成功指标 → Epic → 关联任务 → 验证方式，作为多波次自动推进时回溯预设目标的锚点
- 交付摘要、最终出口条件
- **DONE 任务必须对应卡片中的验证证据、审查证据、审计证据**

---

## 8. 一致性检查清单

1. TASKS.md 每任务在 CARDS.md 有对应卡片
2. TASKS.md 每 Wave 在 SCHEDULE.md 有对应
3. SCHEDULE.md 每 Gate 由蓝图 scope 支撑
4. prefix 全局唯一
5. 文件链接相对路径且有效
6. DONE 卡有验证/审查/审计证据
7. 不虚构角色或基础设施
8. 并行任务写域不相交
9. 所有权映射与分支/Worktree 一致
10. CHECKLIST/RUNBOOK 与排期门禁对齐（十件恒在，无部署面时为 N/A + 依据形态）
11. review-report.md 中占位 verdict 已替换，且 BLOCK 级问题已解决
12. DONE 卡声明了可执行『验收命令』（非 TODO），并经 `task_progress.py verify` 实跑通过
13. TASKS.md 含非占位『追溯矩阵』，成功指标可回溯到任务
14. 高风险任务（auth/权限/DB schema/生产）标注风险等级，DONE 时留有人工签核证据
15. 跳过验收实跑（`--skip-verify`）的 DONE 任务必须带原因并留痕（`evidence/skip-verify-ledger.json` + progress `[SKIP-VERIFY]` 戳）；收口时亮灯 WARN 但不拦
16. 全 pack 无 `[TODO` / `[必填` 占位残留（wave-closeout 起机器强制）
17. 蓝图无 `〔推测〕` 未转正标记——推测清单已在定稿 gate 逐条呈批（wave-closeout 起机器强制）
18. CHECKLIST/RUNBOOK 的 N/A 条目均带「依据：」（wave-closeout 起机器强制）
19. 任务卡技术事实与仓库一致：验收命令引用的工具/路径真实存在（fresh-eyes 验收维度 12）

---

## 9. 执行隔离策略

### 模式选择（规则表，Phase 1 推导 execution_mode / delegation_mode 用）

按序判定，首个命中生效（互斥，无裁量）：

| # | 条件                                                     | 模式                                 |
|---| -------------------------------------------------------- | ------------------------------------ |
| 1 | 任务 ≤ 3                                                 | `single-worktree` + `direct`         |
| 2 | 任务 > 3 且同波次并行任务的可写边界互不相交              | `multi-worktree` + `parallel-agents` |
| 3 | 任务 > 3（可写边界存在交叠——交叠任务排入不同波次串行） | `multi-worktree` + `delegated`       |

推导结果属 `ai-inferred`，在蓝图 §10 标注并随 Phase 0.5 呈批。

### 硬约束

- `parallel-agents` 必须声明 Merge Gate
- 同一文件同时只能一个 Writer Agent
- Worktree root 默认 `./.worktree/<task-id>`
- 证据和审计留痕在 repo root 或持久化路径，不用 `/tmp`

### 人机协同安全约束（AI 与他人共享 repo 时强制）

AI 全自动推进时，默认 repo 里可能有人类协作者或其他 Agent 的未提交改动与 commit。以下约束保证 AI 只对自己负责的产物负责，绝不误伤他人：

1. **只提交自己编辑过的文件**：提交必须显式列出本任务/波次实际改动的文件（`git_task_checkpoint.py --file`，内部用隔离索引），
   **禁止 `git add -A` / `git add .` / `git commit -a`** 这类会夹带工作区他人改动的裸提交。
2. **提交前核对暂存区**：checkpoint 脚本会校验暂存内容不超出显式文件列表，出现意外路径即报错中止。
3. **禁止回滚/覆盖他人工作**：不得 `git revert` 他人 commit、`git reset --hard` 越过他人提交、`git checkout --`/`git restore` 丢弃他人工作区改动、`git stash` 他人改动、`git clean` 删除未跟踪文件。
   自己引入的问题只回滚自己的波次收口 commit（`git revert <own-wave-commit>`）。
4. **禁止 force push**：任何情况下不对共享分支 `push --force` / `--force-with-lease`；远端冲突时停下报告，交人类处置。
5. **受保护分支不直推**：`main`/`master`/`release`/`develop`（可经 `--protected-branch` 或环境变量扩充）默认拒绝直推，
   走任务/波次分支 + PR 合并；确需直推须显式 `--allow-protected-push` 并留痕。此约束由 `git_task_checkpoint.py` 机器强制。
6. **开工先同步基线**：波次开始前 `git fetch` 对齐远端，避免在陈旧基线上产生大面积冲突；rebase/merge 遇冲突且涉及他人改动时停下报告，不擅自取舍。
7. **冲突即停**：任何涉及他人改动的合并冲突，AI 不自行拍板，记录到 blocked-tasks.md 并暂停等人类决策。

### trunk 直推门禁（trunk-based 开发场景）

不是所有团队都走 feature-branch——单人/小团队 trunk-based 开发直接在 main 上干，「一刀切禁直推 main」会误伤。解法是把「禁推 main」拆成两件事分别处理：

- **协作保护（force / non-fast-forward / 删远程分支）**：所有模式**永不下线**，逃生阀也不豁免——哪怕 main 是你的主战场，强推照样会抹掉别人的提交。确需强推请人工 `git push --no-verify` 并自负其责。
- **未审核内容直落 trunk**：由 push gate 模式判定，不再一刀切禁。

两个旋钮（脚本与 hook 共用同一套语义）：

| 旋钮 | 默认 | 作用 |
|------|------|------|
| `PLAN_DOC_SUITE_TRUNK_BRANCH` / `--trunk-branch` | 空（未声明） | 声明 trunk（如 `main`）；声明后该分支从「禁直推」变为「按 gate 判定」 |
| `PLAN_DOC_SUITE_PUSH_GATE` / `--push-gate` | `branch` | 直推 trunk 的落地门禁模式 |

| 模式 | 直推 trunk 放行条件 | 适用 |
|------|------|------|
| `branch`（默认=现状） | 不放行，走任务/波次分支 + PR | 多人 feature-branch |
| `machine` | 波次收口时 `git_task_checkpoint.py` 自跑 `validate --mode wave-closeout` **且本波次无 skip-verify 任务**，全绿才签发**绑定 commit SHA** 的 gate token，再 push | 单人/小团队 trunk 自动执行 |
| `ai` | 先过 machine 的全部机器校验，**再**需 `--reviewer <标识>` 记录 AI Reviewer 复核 `no findings`，签发 token（记 reviewer） | 要 AI 再把一道关 |
| `off` | 无条件放行（仍签发 off token 供 hook 校验） | 完全信任的本地环境 |

**machine/ai gate 的牙齿**：门禁校验「本波 DONE 任务确实经过机器验证」——若有任务走了 `--skip-verify`（没真跑验收命令），gate **拒签 token**、拒绝直推 trunk。skip-verify 的任务要落 trunk，须显式 `--allow-protected-push` 人工兜底。这保证「验证过才落 main」不被 skip-verify 稀释。

**gate token 生命周期**：token 落 `$(git rev-parse --git-dir)/plan-doc-suite/push-gate-token.json`——住 `.git/` 内，本地、不被 commit、不污染 trunk、clone 不携带。内容含 `sha`（被认证的 closeout commit）/ `mode` / `reviewer` / `issued_at`。

- **签发者（单一权威）**：`git_task_checkpoint.py` 波次收口时，验证全绿才写 token（`sha` = 刚创建的 closeout commit）。验证不过 → 不写 token、不 push → 记 `push blocked`，正常进下一波（不 deadlock）。
- **校验者（两道）**：脚本内 push 前判定；pre-push hook 作 backstop——读 token，`token.sha` == 正在 push 的 commit 才放行。**收口后若又追加未验证 commit，SHA 变了 token 即失效 → 自动拦**。这是门禁的牙齿。

**防伪造的诚实边界**：token 由脚本在**真实 re-verify 通过后**签发、绑 SHA，挡住的是「偷懒 / 静默绕过」（与 skip-verify 同哲学）。**挡不住蓄意伪造**——能执行 shell 的 AI 理论上可手写 token 或 `--no-verify`。真要硬防蓄意绕过，需**服务端**受保护分支规则（GitLab/GitHub），那在仓库服务端，不在本技能包内。

### 仓库侧双保险（可选 hook）

`install_git_guard_hooks.py --repo <path>` 装一个 pre-push hook，把「拒绝 force/non-fast-forward、拒绝直推受保护分支、拒绝删除受保护远程分支」下沉到 repo 层，不管 AI 用脚本还是裸 `git push` 都拦。

- **静默放行正常流程**：任务/波次分支的快进 push 不触发，零摩擦，不阻塞后台执行。
- **流水线逃生阀**：`PLAN_DOC_SUITE_ALLOW_PROTECTED_PUSH=1` 豁免「受保护分支/trunk 直推」，供确需直推的 CI 管线设置。**逃生阀不豁免 force/non-fast-forward/删远程分支**——这三类协作保护永不下线。
- 边界：hook 不进版本库（CI 全新 checkout 需在 setup 阶段重装），且可被 `--no-verify` 绕过——定位是**防手滑的纵深防御一层**，不是铁闸。撞上他人已有的 pre-push hook 时不覆盖（需 `--force`），`uninstall` 只删本工具生成的 hook。上述约束 1/3/6/7 无原生 hook 触发点，仍靠规范约束。

---

## 10. Agent 调度策略

| 角色           | 触发条件        | 职责                     |
| -------------- | --------------- | ------------------------ |
| PM Agent（主） | 始终            | 侦察、访谈、拆任务、分配、监控、汇报 |
| Worker Agent   | 任务 > 3 或并行 | 执行 1-3 张任务卡        |
| Reviewer Agent | Phase 2.5 验收 / 风险等级=高的任务 DONE 时 | fresh-eyes 验收（契约见 `review-protocol.md` §3） |
| Awaiter        | 长耗时操作      | build/test 等 > 30s 命令 |

### Worker Agent 契约 Prompt 模板

分派 Worker 时，必须提供以下 prompt 段落（从当前任务卡的 CARDS.md 提取参数填充）：

```
你是 Plan Doc Suite 的 Worker Agent。你只执行以下 1 张任务卡，不扩域。

## 当前任务
- 任务卡: {TASK_ID} — {TASK_NAME}
- 分支: {BRANCH}
- 可写边界: {FILES}（只能修改这些文件，触碰其他文件视为越界）

## 执行协议
1. 先读 CARDS.md 确认"依赖"已全部 DONE
2. 只修改"可写边界"列出的文件，不碰其他
3. 修改后必须运行验证命令（从"必要验证"字段获取）
4. 完成后回报: task_id + 修改的文件 + 验证结果 + checkpoint commit hash

## 阻塞协议
- 如遇到困难，尝试"备选策略 A"→ 失败后尝试"备选策略 B"
- 2 次失败后报告阻塞原因，由 PM 决定下一步
- 不要自行放弃或扩域
```

### 职责泳道

| 泳道       | 职责                                   |
| ---------- | -------------------------------------- |
| 验证负责人 | 验证任务交付物、运行测试、生成验证报告 |
| 代码审查人 | diff review、风险标记、合并前 review   |
| 安全审查人 | auth/权限/trust boundary 审查          |
| 发布负责人 | release prep、分支同步、push、PR       |
| 文档负责人 | 文档同步、changelog 更新               |
| 架构审查人 | 架构审查、failure mode、数据流         |

lean-team 时一人可兼多职，显式记录。

### 越界检测机制

1. **执行前**: Worker 从 CARDS.md 读取可写边界文件列表
2. **执行后**: 运行 `scripts/task_progress.py validate-scope <task_dir> <task_id> --files <touched_files>`
3. **Review 时**: Reviewer 再次运行 validate-scope 复核
4. **越界处理**: 记录到 progress.md（任务 EVIDENCE 字段标注 `[SCOPE VIOLATION]`）；在 review-report.md 追加 `## 越界报告`；如越界修改造成冲突，标记任务为 BLOCKED 等待 PM 决策

---

## 11. 阻塞恢复协议

```
尝试 A（首选策略）→ 失败
  → 尝试 B（备选策略 1）→ 失败
    → 尝试 C（备选策略 2 或 AI 动态生成）→ 失败
      → 写入 blocked-tasks.md
      → 继续下一个任务
```

- 每任务在 CARDS.md 中预定义 ≥1 个备选策略（A 必填，无第二备选时 B 写「无 — 依据：<原因>」）
- 连续 2 次失败必须反思假设、换方向
- 全部失败后记录：阻塞原因、尝试历史、解除条件（与 blocked-tasks.md 模板字段一一对应）

### skip-verify 逃生口边界

原则：在遵循规范的前提下给 AI 最大自动执行权限——能自动推进就别停，实在达不成就如实记录阻塞供复盘。

- **正当用途仅一种**：任务确无可执行验收命令（纯文档、人肉目测的 UI 等）。此时 `mark-done --skip-verify` 必须带 `--skip-reason "<原因>"`，否则 `exit=1` 拒绝。
- **达不成不走 skip**：验证失败 / 任务执行不下去，一律走 `mark-blocked` 记录尝试历史与解除条件，**不得用 skip-verify 蒙混标 DONE**。这是「达不成写清阻塞原因」与「跳过验证」的分界。
- **强制留痕**：skip 时写 durable ledger `evidence/skip-verify-ledger.json`（任务/原因/时间/签核），并在 progress.md 该任务证据栏盖 `[SKIP-VERIFY]` 戳。ephemeral 环境重建后仍可复盘。
- **亮灯不拦**：`validate_doc_pack.py --mode wave-closeout` 把所有 skip-verify 任务列为 `[WARN]`（计入 `warned`，不计 `failed`，`exit=0`），收口照常推进——亮灯供事后复盘，不阻断自动化。

---

## 12. Git 审计检查点

### 任务卡完成

1. 更新 CARDS.md / TASKS.md / progress.md
2. `git_task_checkpoint.py` 隔离提交（仅任务相关文件）
3. 自动将 ownership-map.json 纳入同一 commit，记录 `last_checkpoint_commit: "pending"`
4. commit message 默认中文，含任务 ID
5. 有 remote 则 push；否则记录 blocked push + local commit hash

> ownership-map 中 `last_checkpoint_commit` 在 task checkpoint 时保持 `"pending"`，
> 真实 SHA 在波次收口时统一回填。这样可以保证每次 checkpoint commit 都原子包含
> ownership-map，不会留下脏工作区。`git_task_checkpoint.py` 会把真实 SHA
> 记到 `evidence/runtime-pending-checkpoints.json`，供波次收口时回填。
> 这样在 ephemeral 开发环境重建后，task dir 下 evidence 内的 durable ledger
> 仍可保留任务级 checkpoint 线索。

### 波次收口（一波一验证、一波一提交推送）

**约定**：每个波次是独立的可追溯单元。波次内任务全部 DONE/BLOCKED 落定后，必须走完整收口三步，
**不允许跨波次攒着一起提交**——一个波次对应一个收口 commit，是可追溯性的地基。

1. **一波一验证**：对本波次 DONE 任务复跑 `verify`（声明了验收命令的），
   并跑 `validate_doc_pack.py --mode wave-closeout` + `task_progress.py check`，全绿才收口
2. 更新 SCHEDULE.md / review-report.md 等汇总文件
3. **一波一提交**：同一条 `git_task_checkpoint.py` 收口命令在传入 `--ownership-map` 且省略 `--task-id`
   时，自动读取 task dir 下 `evidence/runtime-pending-checkpoints.json`，回填 ownership-map.json
   中所有 `"pending"` 为真实 SHA；单次收口 commit。**message 规范：主体描述本波交付的业务成果，
   而非「验证通过」这类无差别套话**——格式 `<type>(<slug>-w<N>): <本波做成了什么>`：
   - `type` 反映本波真实变更性质：`feat` / `fix` / `refactor` / `perf` / `docs`，禁止清一色 `chore`
   - scope 用 `<slug>-w<N>` 锚定波次，保留 `git log --grep` 按波次定位与 `git revert` 整波回滚能力
   - 主体一句话说清业务内容（如 `feat(payment-gw-w1): 接入支付宝/微信双渠道与统一路由`），
     可选 body 追加任务清单与验证结论；**不要把「验证通过」当标题**
   - 反例：`chore(wave-1): 收口 W1 — 验证通过`（十波十条一个样，`git log` 无从追溯）
4. merge/reconcile lane branches + 清理 retired worktrees
5. **一波一推送**：收口 commit 立即 push（`--push`）；无 remote 或 push 受阻时，
   如实记录 `push blocked` + 本地 commit hash + 阻塞原因，不静默跳过

> 为什么强制分波提交：把每个波次钉成一个 commit 边界，后期线上出问题时，
> `git log` 一眼定位到「哪一波引入」，`git revert <wave-commit>` 可整波回滚，
> 不必在混合提交里翻找。这是全自动执行下问题追溯的地基。

### 时间戳

所有 runtime 和 durable ledger 时间戳用 `Asia/Shanghai`。

---

## 13. 内部文件引用规范

- 链接 = repo-relative 路径
- 脚本调用 = `scripts/<name>.py` with args
- 模板插值 = `{{VAR}}`（全大写）
- evidence root = `./evidence/`（默认）
