---
name: git-fork-upstream-sync
description: Fork 上游同步模板。覆盖 upstream remote 校验、默认分支识别、sync branch 集成、merge 保留本地二开、tag 同步策略，以及目录级 overlay sync。当用户提到 fork 仓库同步、同步上游、upstream、保留本地二开、merge upstream、overlay sync、目录级同步时路由到此。
license: MIT
user-invocable: true
disable-model-invocation: false
---

# 🔀 炼器模板 · Fork Upstream Sync

## 适用场景

当需要处理以下任务时启用：

- Fork 了上游仓库后，需要持续同步原仓库更新
- 保留本地二次开发内容，不想被上游更新覆盖
- 不确定本地目标分支、上游默认分支、`origin/upstream` 配置
- 需要同步 tag，但不想把无关本地 tag 一起推上去
- 只想同步某个目录、模块或技能集合，而不是整仓硬合并

## 默认推荐策略

```yaml
默认模式:
  sync_mode: git-history-sync
  integration_mode: sync-branch
  merge_strategy: merge
  dirty_worktree_policy: abort
  tag_mode: missing-only

核心原则:
  - 不直接在主分支上同步
  - 先建 sync 分支，再合上游
  - 上游独有改动优先同步
  - 本地独有二开优先保留
  - 同一区域双方都改时，人工裁决
```

## 模式选择

### 1. `git-history-sync`

适用：

- 你的仓库是真正的 Git Fork
- 目标是把上游分支历史同步进自己的分支
- 希望保留 commit 历史与 merge 轨迹

### 2. `tree-overlay-sync`

适用：

- 只同步某个目录、模块、模板、技能集
- 上游内容已在本地某目录、压缩包或临时 checkout 中
- 不想整仓 `merge`，只想按文件级正向同步

## 输入契约

### 必填输入

- `upstream_url`：上游仓库 URL

### 常用可选输入

- `repo_path`：当前仓库路径，默认 `.`
- `upstream_remote`：默认 `upstream`
- `origin_remote`：默认 `origin`
- `upstream_branch`：默认 `auto`
- `target_branch`：默认 `auto`
- `sync_mode`：`git-history-sync` 或 `tree-overlay-sync`
- `integration_mode`：`sync-branch` 或 `direct-merge`
- `merge_strategy`：`merge` 或 `rebase`
- `tag_mode`：`none`、`missing-only`、`all`
- `dirty_worktree_policy`：`abort`、`stash`、`commit-required`

## 执行 workflow

### A. `git-history-sync` 标准流程

#### 1. 预检仓库状态

先确认：

- 当前目录是 Git 仓库
- 工作区是否干净
- `origin` 是否存在
- `upstream` 是否已配置；未配置则用给定 URL 添加
- 上游默认分支与本地目标分支分别是什么

优先运行：

```bash
python scripts/preflight_sync.py --repo . --upstream-url <url>
```

#### 2. 拉取远程信息

```bash
git fetch origin --tags
git fetch upstream --tags
```

#### 3. 切出同步分支

默认不要直接在 `main/master` 上硬合：

```bash
git checkout <target-branch>
git pull --ff-only origin <target-branch>
git checkout -b sync/upstream-YYYYMMDD
```

#### 4. 合并上游

默认推荐 `merge`：

```bash
git merge upstream/<upstream-branch>
```

只有明确要求整理历史，且确定本地未共享复杂 merge 历史时，才考虑：

```bash
git rebase upstream/<upstream-branch>
```

#### 5. 处理冲突

冲突裁决铁律：

- 上游独有更新：默认同步
- 本地独有二开：默认保留
- 双方都改同一区域：逐块合并，记录取舍理由

#### 6. 校验

至少完成：

- `git diff --stat <target-branch>...HEAD`
- 关键测试 / lint / build
- 关键目录或模块 smoke check
- 必要时补 `CHANGELOG`、版本说明、同步说明

#### 7. 合回目标分支并推送

```bash
git checkout <target-branch>
git merge sync/upstream-YYYYMMDD
git push origin <target-branch>
```

tag 默认只同步上游新 tag：

- `tag_mode=none`：不推 tag
- `tag_mode=missing-only`：只推 origin 没有、但本地已 fetch 到的上游 tag
- `tag_mode=all`：明确要求时才 `git push origin --tags`

### B. `tree-overlay-sync` 目录级流程

#### 1. 盘点目录差异

```bash
python scripts/overlay_inventory.py --upstream <upstream-dir> --local <local-dir>
```

#### 2. 分类文件

- `upstream_only`：上游新增，本地没有，可评估引入
- `local_only`：本地特有，默认保留
- `common_same`：无需动作
- `common_diff`：逐个判断是否属于正向优化

#### 3. 正向同步策略

目录级同步不做无脑覆盖：

- 上游修 bug、增强兼容性、补校验、补文案路由：优先吸收
- 本地新增模块、扩展路由、定制目录、企业私有内容：保留
- 上游回退了你本地强化能力：拒绝覆盖

#### 4. 验证

同步后至少执行：

- 差异复查
- 目标目录脚本语法检查
- 相关校验脚本
- 必要时记录“哪些来自上游，哪些继续保留本地实现”

## 输出模板

```markdown
【同步模式】

- git-history-sync / tree-overlay-sync

【仓库现状】

- origin:
- upstream:
- target branch:
- upstream branch:
- dirty worktree:

【默认策略】

- integration_mode:
- merge_strategy:
- tag_mode:

【同步动作】

1. 预检：
2. fetch：
3. sync 分支：
4. 合并 / overlay：
5. 校验：

【冲突裁决】

- 上游保留：
- 本地保留：
- 人工合并：

【后续动作】

- 是否推送：
- 是否同步 tag：
- 是否需要 PR：
```

## scripts/ 工具

- `scripts/preflight_sync.py`
  - 识别 Git 仓库、remotes、当前分支、默认分支候选、dirty worktree 与推荐命令
  - 适用于整仓 Fork 同步前的预检
- `scripts/overlay_inventory.py`
  - 盘点上游目录与本地目录的文件差异
  - 适用于目录级 overlay sync 前的文件分类

## 参考资料

- **场景示例**：需要快速判断应该选哪种模式、如何给出输入时，读取 `references/examples.md`
- **策略矩阵**：需要决定 `merge/rebase`、`sync-branch/direct-merge`、`tag_mode` 时，读取 `references/strategy-matrix.md`

## 检查清单

- [ ] 已确认当前同步是整仓还是目录级
- [ ] 已确认 `origin`、`upstream`、目标分支与上游分支
- [ ] 默认未直接在主分支操作
- [ ] 已明确 `merge_strategy` 与 `tag_mode`
- [ ] 已按“上游独有 / 本地独有 / 双方都改”分类处理
- [ ] 已完成至少一轮校验后再推送
