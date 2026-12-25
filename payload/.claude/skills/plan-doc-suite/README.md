# Plan Doc Suite

> 访谈驱动的结构化规划文档生成器 + AI 全自动执行引擎。
> AI 担任 PM：**仓库侦察 → 访谈共识 → 蓝图定稿呈批 → 任务拆解 → 排期分配 → fresh-eyes 验收 + 用户确认 → 自主推进执行 → 验证收口**。
> 为「AI 后台静默全自动交付」而生：任务级验收门禁、波次级验证提交推送、人机协同不误伤、trunk 直推可控。
> v3 起为「执行者可能是判断力有限的 AI」设计：判断点只归属机器/用户/独立验收视角，产出固定十件，内容强制可溯源。

---

## 这是什么

Plan Doc Suite 把「一句话需求」变成一套**可执行、可验证、可追溯**的规划文档包（doc pack），再由 AI Agent 按任务卡自主领取执行、验证、提交，直到交付或如实记录阻塞。

它解决的核心矛盾是：**AI 全程自动调度时，既是运动员又是裁判**。本技能在两端各设一套裁判：

- **执行期**：机器门禁（`verify` 实跑、隔离提交、gate token）把「AI 说做完了」变成「机器验证做完了」；
- **规划期**（v3 新增）：访谈协议把「AI 编的需求」变成「用户说的需求」，fresh-eyes 验收把「自己写自己审」变成「独立视角验收」。

### 入口规则（无裁量）

本 skill 由**用户显式调用**（`/plan`）触发，触发即走全流程、产出固定十件。AI 认为任务过小时只能建议「直接执行、不走规划」并等用户裁决——禁止接受调用后私自缩水产出。

---

## 八阶段工作流

| 阶段 | 名称 | 产出 / 动作 |
|------|------|------|
| **Phase 0a** | 仓库侦察 | 五项侦察（技术栈/测试设施/模块地图/Git 工作流/历史 pack）→ 摘要呈现。先做功课再提问 |
| **Phase 0b** | 访谈循环 | 围绕必答域 D1–D12 分轮提问（每轮 ≤3 问、每问带侦察依据 + 候选答案）；答案归类三来源 |
| **Phase 0.5** | 蓝图定稿呈批 ⬅ **必须等批准** | 呈报定稿块 + **AI 推测清单逐条呈批**；批准后推测转正。不受 `INTERACTIVE` 影响始终暂停 |
| **Phase 1** | 任务拆解（AI as PM） | 按 Epic 拆独立任务卡：ID/Wave/依赖/交付物/**验收命令**/可写边界/备选策略/风险等级 |
| **Phase 2** | 排期与 pack 生成 | 生成**固定十件**到 `docs/plans/`（见下） |
| **Phase 2.5** | fresh-eyes 验收 + 用户确认 ⬅ **必须等批准** | 独立视角按 12 维验收（输入只有 pack 文件），BLOCK 清零后呈报用户 |
| **Phase 3 / 3.5** | 自主推进执行 | `/goal` 无人干预循环：领任务 → 执行 → **verify 实跑** → checkpoint → 波次收口。智能阻塞恢复 |
| **Phase 4** | 验证与收口 | `validate --mode wave-closeout` + `check` + `deps` + fresh-eyes 终验对照成功指标 |

---

## 快速上手

### 1. 生成 pack

```bash
python3 scripts/init_doc_pack.py "支付网关重构" --slug payment-gw --prefix PG
```

生成**固定十件**（核心五 + 进度三 + 发布二）到 `docs/plans/`：

```
docs/plans/payment-gw_blueprint.md          # 权威设计文档
docs/plans/payment-gw_tasks/
    ├── SCHEDULE.md        # 波次排期、泳道、Gate
    ├── CARDS.md           # 单任务执行卡（验收命令、可写边界、备选策略）
    ├── TASKS.md           # 任务总表 + 追溯矩阵
    ├── ownership-map.json # task ↔ owner ↔ branch 映射
    ├── review-report.md   # fresh-eyes 验收报告
    ├── progress.md        # 进度追踪
    ├── blocked-tasks.md   # 阻塞记录
    ├── CHECKLIST.md       # 发布检查（无部署面时逐节 N/A — 依据：<访谈结论>）
    └── RUNBOOK.md         # 切流回滚（同上 N/A 模式）
```

CHECKLIST/RUNBOOK **无条件生成**——「无部署风险」是访谈里被记录的判断，不是静默省略。

### 2. 侦察 + 访谈填充蓝图与任务卡

Phase 0a/0b/1 由 AI 按 `references/interview-protocol.md` 协议执行：先侦察仓库，再带着依据分轮提问。**内容只能来自侦察事实、用户答复、已呈批推测三来源**——尤其验收命令必须是本仓库真实可跑的命令，否则门禁形同虚设。

### 3. 执行（DAG 自主推进）

```bash
TD=docs/plans/payment-gw_tasks
python3 scripts/task_progress.py next-ready $TD        # 看哪些任务就绪
python3 scripts/task_progress.py start   $TD PG-001    # 领任务 TODO→IN_PROGRESS
# ... AI 执行实际工作 ...
python3 scripts/task_progress.py verify  $TD PG-001    # 实跑验收命令
python3 scripts/task_progress.py mark-done $TD PG-001 --evidence "commit abc123"
```

### 4. 波次收口（一波一验证一提交推送）

```bash
python3 scripts/validate_doc_pack.py --task-dir $TD --mode wave-closeout
python3 scripts/git_task_checkpoint.py --file <本波产物> \
    --ownership-map $TD/ownership-map.json \
    --message "feat(wave-1): 支付网关双渠道接入并统一路由" --push
```

---

## 脚本速查

| 脚本 | 用途 |
|------|------|
| `init_doc_pack.py` | 生成固定十件 pack（v3 起 CHECKLIST/RUNBOOK 无条件生成） |
| `task_progress.py` | DAG 依赖解析、进度追踪、阻塞传播、越界检测、验收实跑（verify） |
| `validate_doc_pack.py` | 检查 pack 结构/验收命令/追溯矩阵/占位残留/推测标记/N-A 依据；分 draft/wave-closeout/release-ready 三档 |
| `git_task_checkpoint.py` | 任务级隔离 checkpoint commit；受保护分支门禁 + trunk 直推 gate |
| `git_task_workspace.py` | 管理 multi-worktree 执行环境（owner / write_scopes 登记） |
| `install_git_guard_hooks.py` | 安装 pre-push 守护 hook：拦 force/受保护分支直推，trunk 走 token 校验 |
| `install_doc_pack_workflow.py` | 安装 CI 校验 workflow |

### task_progress.py 子命令

| 命令 | 作用 |
|------|------|
| `next-ready <dir>` | 列出依赖已满足的就绪任务 |
| `start <dir> <id>` | 领任务：TODO→IN_PROGRESS，校验依赖 |
| `verify <dir> <id>` | 实跑任务卡的验收命令，按期望结果退出码判定 |
| `mark-done <dir> <id> --evidence <e>` | 标记 DONE（内置 verify 硬门禁 + 高风险签核门禁） |
| `mark-blocked <dir> <id> ...` | 记录阻塞，自动级联传播到下游 |
| `deps <dir>` | 打印依赖拓扑分层，检测环形依赖 |
| `check <dir>` | 校验状态机一致性 |
| `status <dir>` | 全局视图：next-ready / blocked / layers / violations |
| `validate-scope <dir> <id> --files ...` | 越界检测：文件是否在可写边界内 |

---

## 门禁体系（防 AI 自评放水 + 目标不漂移）

这套技能的核心价值是把「AI 说做完了」变成「机器验证做完了」，v3 起进一步把「AI 编的规划」变成「访谈拿到的规划」。按维度分四层：

### 规划期门禁（v3 新增）

| 门禁 | 机制 | 归属 |
|------|------|------|
| **侦察前置** | 五项侦察未完成禁止发问；无依据空问违规 | 协议 |
| **推测呈批** | ai-inferred 内容行内标记，蓝图定稿 gate 逐条呈批；未转正标记 wave-closeout 起机器拦截 | 用户 + 机器 |
| **占位残留** | 全 pack `[TODO` / `[必填` 残留 wave-closeout 起 FAIL（draft 放行骨架期） | 机器 |
| **N/A 依据** | CHECKLIST/RUNBOOK 的 N/A 条目必须带「依据：」 | 机器 |
| **fresh-eyes 验收** | 验收者输入只有 pack 文件（禁带写作上下文）；12 维逐项核查带证据坐标 | 独立视角 |

### 任务级门禁

| 门禁 | 机制 | 触发 |
|------|------|------|
| **可执行验收契约** | 每卡声明 `验收命令` + `期望结果`；`mark-done` 内部实跑 `verify`，不过就拒绝 | 卡片声明了验收命令 |
| **高风险人工闸门** | 风险等级为「高」的任务，`mark-done` 必须带 `--human-approved <signoff>` | auth/权限/DB schema/生产变更 |
| **越界检测** | `validate-scope` 校验触碰文件是否超出可写边界，`fail-closed` | 每任务执行后 |
| **skip-verify 留痕** | 跳过验收必须带 `--skip-reason`，写 durable ledger + progress 盖 `[SKIP-VERIFY]` 戳 | 确无可执行验收命令时（如纯文档） |

> **skip-verify 的正确边界**：任务**执行失败/达不成** → 走 `mark-blocked` 记录阻塞（含 3 策略尝试历史 + 解除条件），**不是** skip。skip 仅限「任务压根没有可执行验收命令」这一种，且强制留痕、收口时亮灯 WARN（不拦收口）。

### 波次级门禁

**一波一验证、一波一提交推送**——每个波次是一个独立的可追溯单元：

1. **一波一验证**：全波 `verify` + `validate --mode wave-closeout` + `check` 全绿才收口
2. **一波一提交**：单条波次收口 commit，message **讲清业务成果**（`feat(wave-1): 支付网关双渠道接入`），不是 `chore: 验证通过` 流水账
3. **一波一推送**：立即 push；无 remote 或受阻则记 `push blocked` + 本地 hash + 原因

> **为什么**：一波一 commit = 一个可追溯边界。线上出问题 `git log` 一眼定位「哪波引入」，`git revert <wave-commit>` 整波回滚。

### 目标追溯

`TASKS.md` 的**追溯矩阵**（成功指标 → Epic → 任务 → 验证方式）在 wave-closeout 时强制校验；Phase 4 终验按 fresh-eyes 口径对照成功指标逐条给证据，防止多波次执行后整体偏离预设目标。

---

## 人机协同安全（AI 不误伤他人代码）

| 保护 | 机制 |
|------|------|
| **只提交自己的文件** | `git_task_checkpoint.py` 用隔离索引 + 显式文件列表；禁裸 `git add -A` |
| **不回滚他人改动** | 禁 `reset --hard`/`clean -fd`/`checkout 他人文件`/revert 非本会话 commit（行为红线） |
| **不 force push 共享分支** | pre-push hook 硬拦 force/non-fast-forward（机器强制） |
| **受保护分支不直推** | `main/master/release/develop` 默认拒绝直推，脚本 + hook 双校验 |
| **开工先同步基线** | 波次开工前 `git fetch`，push 被拒不强推 |

---

## Trunk 直推门禁（在 main 上用 AI 自动执行）

如果你就在 `main` 上开发并用 AI 自动执行，一刀切禁 main 会误伤。本技能把「禁推 main」拆成两件事：**覆盖他人提交的保护永不下线**，**未审核内容落 main 由门禁模式判定**。

```bash
export PLAN_DOC_SUITE_TRUNK_BRANCH=main      # 声明 trunk：从「禁推」变「按门禁放行」
export PLAN_DOC_SUITE_PUSH_GATE=machine      # 选门禁模式
```

| 模式 | 直推 trunk 放行条件 | 适用 |
|------|------|------|
| `branch`（默认） | 禁直推，走 PR 分支 | 多人 feature-branch |
| **`machine`** | wave-closeout 验证全绿 → 签发绑 commit 的 token → 放行 | 单人/小团队 trunk 自动执行 |
| `ai` | AI Reviewer 复核 `no findings`（带 `--reviewer`）→ 签发 token | 要 AI 再把一道关 |
| `off` | 无条件放行 | 完全信任的本地环境 |

**machine 门禁的牙齿——token 绑 commit SHA**：验证通过时脚本签发 `push-gate-token.json`（落在 `.git/` 内，不进 commit、不污染 trunk）。push 时校验 `token.sha == 待推 commit`。收口后偷加未验证的提交 → sha 对不上 → 自动拦。AI 无法为不存在的 commit 预造 token。完整生命周期见 `references/core-spec.md` §9。

```bash
# 安装 machine 模式 hook
python3 scripts/install_git_guard_hooks.py --repo . --trunk-branch main --push-gate machine
```

---

## 环境变量总览

| 变量 | 默认 | 作用 |
|------|------|------|
| `PLAN_DOC_SUITE_INTERACTIVE` | `0` | `1` = 波次收口后暂停等确认；`0` = 自动推进（CI 推荐）。**不影响两道用户 gate（蓝图定稿/pack 批准）——它们始终暂停** |
| `PLAN_DOC_SUITE_TRUNK_BRANCH` | 空 | 声明 trunk 分支，启用 trunk 直推门禁 |
| `PLAN_DOC_SUITE_PUSH_GATE` | `branch` | trunk 直推门禁模式：branch/machine/ai/off |
| `PLAN_DOC_SUITE_PROTECTED_BRANCHES` | — | 逗号分隔，追加受保护分支 |
| `PLAN_DOC_SUITE_ALLOW_PROTECTED_PUSH` | — | `=1` 逃生阀，豁免「受保护分支/trunk 直推」；**不豁免 force/删分支**（协作保护永不下线） |
| `PLAN_DOC_SUITE_REVIEW_MODE` | `ai-agent` | `human` = 收口要求显式人工签核证据 |

---

## FAQ

**Q：为什么没有部署面也要生成 CHECKLIST/RUNBOOK？**
产出确定性。判断力有限的 AI 拿到「看情况生成」就会选错或偷懒；十件恒在意味着「无部署面」也是一条被访谈记录、可被复盘的判断（`N/A — 依据：<访谈结论>`），而不是一次静默省略。v2 的 `--preset release` / `--without-release-docs` 保留兼容但不再影响文件集合。

**Q：从 v2 的八件 pack 迁移？**
v3 validate 会因缺 CHECKLIST/RUNBOOK 报 FAIL——预期行为。旧 pack 补两件（内容或 N/A + 依据）即合规。

**Q：AI 推测和用户确认怎么区分？**
访谈中用户明说 → `user-stated`；仓库证实 → `repo-verified`；用户没答或说「你定」→ `ai-inferred`，蓝图里带行内推测前缀，定稿 gate 逐条呈批后转正。未转正标记会被 wave-closeout 机器拦截。

**Q：hook 会不会卡死我的后台流水线？**
不会。hook 只在危险 push（force/删分支/直推受保护分支）上 `exit=1`，正常 push（任务/波次分支、快进）静默放行。被拦等价于一次 push 失败，AI 记 `push blocked` 后继续下一波，不 deadlock。CI 可设 `PLAN_DOC_SUITE_ALLOW_PROTECTED_PUSH=1` 逃生——注意它只豁免「受保护分支/trunk 直推」，**不豁免 force/删分支**（协作保护永不下线）。

**Q：hook 和脚本门禁什么关系？**
脚本门禁（`git_task_checkpoint.py`）跟着代码走、不依赖安装，**后台流水线首选**。hook 是仓库侧双保险，拦「不走脚本直接 `git push`」的情况，**本地交互开发用**。两者可叠加。

**Q：门禁能被绕过吗？**
能。门禁挡的是「偷懒/静默绕过」，挡不住蓄意伪造（AI 可手写 token 或 `git push --no-verify`）。定位是**纵深防御一层，不是铁闸**。要硬防蓄意绕过，需服务端受保护分支规则（GitHub/GitLab branch protection），那在仓库服务端、不在本技能包内。

**Q：验证失败和「跳过验证」有什么区别？**
验证失败/任务达不成 → `mark-blocked`（记录阻塞原因、尝试历史、解除条件，供复盘）。「确无可执行验收命令」→ `--skip-verify --skip-reason`（留痕、收口亮灯）。两者别混。

---

## 参考文档

- `SKILL.md` — 八阶段状态机（ETVX）、行为约束表、安全红线
- `references/interview-protocol.md` — 侦察动作清单、访谈提问规范与正反例、三来源规则、呈批格式
- `references/review-protocol.md` — fresh-eyes 验收：agent 契约模板、12 维标准、无 subagent 核对流程
- `references/core-spec.md` — pack 规范、一致性检查清单、执行隔离、trunk 门禁详解、git 审计
- `references/style-adaptation.md` — 结构继承白名单 / 内容携带黑名单
