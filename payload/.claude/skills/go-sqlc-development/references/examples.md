# sqlc Go Development Examples

## 典型触发语句

- “帮我给这个 Go 服务接入 `sqlc`，从 `schema.sql` 和 `query.sql` 生成 repository 层。”
- “现有项目已经有 `sqlc.yaml`，帮我新增一组 query 并接入 `pgx/v5` transaction。”
- “这次 schema migration 之后，`sqlc` 生成代码和 service 调用不一致，帮我排 schema drift。”
- “我想把手写的 `database/sql` 扫描代码迁移到 `sqlc`，同时保留复杂 SQL。”
- “帮我设计 `sqlc` 的 CI gate，至少覆盖 `generate`、`build`、`vet`、`verify`。”
- “这个 query 有很多可选筛选条件，怎么在 `sqlc` 下保持安全和可维护？”

## 推荐输入模板

```text
目标：用 sqlc 完成 [新接入 / 新增 query / drift 修复 / 性能优化 / CI 收敛]

项目上下文：
- 数据库引擎：[postgresql/mysql/sqlite]
- Go driver：[pgx/v5 / pgx/v4 / database/sql]
- config 路径：[sqlc.yaml/sqlc.json]
- schema 来源：[schema.sql / migrations 目录]
- queries 路径：[query.sql / queries/]
- generated 输出目录：[internal/db / pkg/db / ...]

当前问题：
- [编译失败 / 参数类型不匹配 / transaction 边界混乱 / NULL 语义混乱 / schema drift / 查询性能差]

希望输出：
- [最小修复方案 / 新 query 设计 / 配置建议 / repository 接入方案 / CI 方案]
```

## 标准输出骨架

```text
【当前判断】这是 sqlc 的 [接入 / 变更 / 排障 / 优化] 场景
【最小闭环】先确认 config、schema、queries、driver、generated out
【实现方案】
1. 调整/新增 query 与注解
2. 校准 sqlc 配置与 emit/override 选项
3. 生成代码并接入 repository/service
4. 明确 WithTx / context / error boundary
【风险点】schema drift、NULL、动态查询、生成文件被手改、driver 不匹配
【验证】sqlc generate / go build / targeted tests / vet / verify
```

## 高频场景模板

### 1. 新项目初次接入 `sqlc`

建议输出重点：

- 最小目录结构：`schema.sql`、`query.sql`、`sqlc.yaml`
- 推荐先只接一个资源的 CRUD/query，不要一次铺满全部表
- 优先给出 `package`、`out`、`sql_package`、`emit_interface` 等基线
- 说明 generated 代码放哪里、谁负责调用、是否纳入版本控制

### 2. 新增 query

建议输出重点：

- query 名、注解、入参与返回 contract
- 是否用 `sqlc.arg` / `sqlc.narg` / `sqlc.embed`
- 需要落在哪个 `query.sql` 或业务模块 queries 文件
- 新 query 接入哪个 repository/service，不直接改 generated 文件逻辑

### 3. 修复 schema drift

建议输出重点：

- 先比对 schema 来源、query 文件、generated 代码、调用侧签名
- 明确是 schema 改了未 generate，还是 query contract 本身变化
- 若项目已具备 `verify` / `vet`，把它们加入验证链
- 若 drift 涉及 migration，联动 `database-change`

### 4. 复杂 transaction / batch 场景

建议输出重点：

- 哪些 query 需要放在同一事务里
- `WithTx` 应在 service 层还是应用层持有
- 是否适合 `:copyfrom`、`:batchexec`、`:batchone`、`:batchmany`
- 是否需要 `pgx` 驱动能力而非 `database/sql`

### 5. 动态查询与筛选条件

建议输出重点：

- 能否拆成多个稳定 query，而不是拼字符串
- 能否用 NULL guard、命名参数、SQL 宏解决
- 若确实需要运行时拼接，明确边界与白名单，避免 injection

## 常见误区

| 误区 | 后果 | 正解 |
|------|------|------|
| 让 AI 直接修改 generated `.sql.go` | 下次生成被覆盖 | 改 SQL / config / 调用层，而不是改生成结果 |
| 用 `fmt.Sprintf` 拼 where/order 子句 | 注入风险、难测试 | 优先拆 query、白名单排序、命名参数 |
| 一个 queries 文件塞满全库 SQL | ownership 混乱 | 按业务模块拆 queries |
| service 和 repository 都在开事务 | 提交/回滚语义不清 | 统一一个 transaction owner |
| schema migration 不联动 `sqlc` | drift 蔓延 | schema 变更后立刻 generate + build + test |

## 何时下钻 deeper guidance

- 遇到 NULL、类型映射、driver 差异：加载 `config-and-guards.md`
- 遇到 repository/transaction 边界争议：联动 `go-data-access`
- 遇到回归测试设计：联动 `go-testing`
- 遇到 CI / release gate：联动 `go-devops-ci`
- 遇到 migration / schema rollout：联动 `database-change`
