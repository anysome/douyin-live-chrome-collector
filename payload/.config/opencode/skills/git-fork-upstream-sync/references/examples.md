# Fork Upstream Sync 示例

## 场景 1：标准 Fork 仓库同步

### 输入

- `upstream_url=https://github.com/darkit/slog.git`
- `repo_path=.`
- 本地长期维护自己的 `main`

### 推荐

- `sync_mode=git-history-sync`
- `integration_mode=sync-branch`
- `merge_strategy=merge`
- `tag_mode=missing-only`

### 典型流程

```bash
python scripts/preflight_sync.py --repo . --upstream-url https://github.com/router-for-me/CLIProxyAPI.git
git fetch origin --tags
git fetch upstream --tags
git checkout main
git pull --ff-only origin main
git checkout -b sync/upstream-20260323
git merge upstream/main
# 处理冲突 + 校验
git checkout main
git merge sync/upstream-20260323
git push origin main
```

### 适用判断

- 上游更新需要整仓并入
- 本地有长期二开提交
- 希望把“本次同步”单独留痕

## 场景 2：本地与上游分支命名不一致

### 输入

- 上游默认分支：`main`
- 本地稳定分支：`master`
- `origin` 与 `upstream` 都已存在

### 推荐

- 显式传入 `target_branch=master`
- 显式传入 `upstream_branch=main`
- 仍然使用 `sync branch + merge`

### 典型流程

```bash
git fetch origin --tags
git fetch upstream --tags
git checkout master
git pull --ff-only origin master
git checkout -b sync/upstream-20260323
git merge upstream/main
```

## 场景 3：只同步某个目录

### 输入

- 上游目录：`tmp/coding-abyss/skills`
- 本地目录：`skills`

### 推荐

- `sync_mode=tree-overlay-sync`
- 不做整仓 `merge`
- 先盘点，再逐文件判断正向优化

### 典型流程

```bash
python scripts/overlay_inventory.py --upstream tmp/coding-abyss/skills --local skills
```

### 裁决规则

- 上游新增兼容性修复、脚本 shebang 修复、路由增强：吸收
- 本地新增子技能、私有模板、企业定制：保留
- 上游删除了你本地强化能力：拒绝覆盖

## 场景 4：工作区不干净

### 输入

- 当前分支有未提交改动

### 默认策略

- `dirty_worktree_policy=abort`

### 处理建议

- 先提交、stash，或转到独立同步分支后再继续
- 不要在脏工作区直接执行上游同步
