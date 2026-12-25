# sqlc 实战配置流 · quickstart

从 SKILL.md「实战决策顺序」下沉的完整配置与决策细节。按四步走：先定配置 → 定 query contract → 定 transaction 边界 → 定 drift 防线。

## 1. 先定配置，不先改生成结果

**Config v2 推荐格式**：

```yaml
version: "2"
sql:
  - engine: postgresql
    schema: "postgresql/schema.sql"
    queries: "postgresql/query.sql"
    database:
      uri: "postgres://localhost:5432/db?sslmode=disable"
    gen:
      go:
        package: authors
        out: db
        sql_package: pgx/v5
        emit_interface: true
        emit_json_tags: true
        emit_empty_slices: true
```

优先核对：

- config 版本：v2 是推荐格式（v1 已弃用）
- `schema`、`queries` 是否指向正确目录/文件
- `gen.go.package`、`out`、`sql_package` 是否符合项目约定
- 是否启用 `emit_interface`、`emit_empty_slices`、`emit_json_tags`、`emit_prepared_queries`
- 是否需要 `query_parameter_limit`、`rename`、`overrides`、自定义输出文件名
- 是否需要 `database.uri` 启用数据库增强分析（PostgreSQL 支持，MySQL/SQLite 计划中）
- 是否需要 `strict_function_checks`、`strict_order_by` 启用严格检查
- `schema` 是否包含 migration 文件，sqlc 会自动识别 up migration（忽略 down）

## 2. 先定 query contract，再接入业务层

**Query annotations**：

| 注解 | 返回 | 用途 |
|------|------|------|
| `:one` | 单行 + error | 主键查询、唯一索引查询 |
| `:many` | 切片 + error | 列表查询 |
| `:exec` | error only | INSERT/UPDATE/DELETE 不关心返回 |
| `:execrows` | `int64` ( affected rows ) + error | 需确认影响行数 |
| `:execresult` | `sql.Result` + error | 需 `LastInsertId`（MySQL 常用）|
| `:copyfrom` | error only | PostgreSQL `COPY FROM` 批量插入，需 pgx |
| `:batchexec` | `[]error` | 批量执行（pgx batch）|
| `:batchmany` | `[][]T` + error | 批量查询（pgx batch）|

至少明确：

- 使用 `:one`、`:many`、`:exec`、`:execrows`、`:execresult`、`:copyfrom`、`:batchexec`、`:batchmany` 还是 batch 注解
- query 名是否表达业务意图，而不是纯 SQL 细节
- 参数是否命名，是否需要 `sqlc.arg` / `sqlc.narg`
- 结果是否要 `sqlc.embed` 复用已有 model 结构
- 多表 JOIN 时是否用 `sqlc.embed(table)` 避免扁平化字段爆炸
- 字段/表名生成是否满意，是否需要 `rename` 覆盖

## 3. 先定 transaction 边界，再谈 repository 结构

优先规则：

- `Queries` / generated methods 只做执行与扫描
- transaction 由 service 或明确的 unit-of-work 层控制
- 需要事务时优先使用 generated `WithTx`，不要偷偷新开连接或隐藏事务
- 批量写入时先确认 driver/engine 是否支持 `:copyfrom` 或 batch API

**`:copyfrom` 与 batch 限制**：

```yaml
# :copyfrom 需要 pgx/v4 或 pgx/v5，且必须配置 sql_driver
sql:
  - engine: postgresql
    gen:
      go:
        sql_package: pgx/v5
        sql_driver: github.com/jackc/pgx/v5
```

## 4. 先定 drift 防线，再做 schema 演进

至少保证：

- schema 来源清晰，可由 migration 或集中 DDL 表达
- sqlc 支持解析以下迁移工具的文件：atlas、dbmate、golang-migrate、goose、sql-migrate、tern
- 每次 schema/query 改动后重新生成并检查调用侧
- CI 至少覆盖 `sqlc generate`、`go build ./...` 与必要测试
- 有条件时引入 `sqlc vet` 作为质量 gate
- `sqlc verify` 需 sqlc cloud，用于验证 schema 变更对现有查询的影响
