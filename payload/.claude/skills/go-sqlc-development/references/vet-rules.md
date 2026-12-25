# sqlc vet / verify 规则 · vet-rules

从 SKILL.md 下沉的 `sqlc vet` 与 `sqlc verify` 完整配置与说明。用于 schema drift 防线与质量 gate。

## `sqlc vet` 规则配置

`sqlc vet` 使用 CEL (Common Expression Language) 表达式定义规则：

```yaml
version: "2"
sql:
  - engine: postgresql
    schema: schema.sql
    queries: query.sql
    rules:
      - sqlc/db-prepare  # 内置：检查查询能否被数据库 prepare
    gen:
      go:
        package: db
        out: db
```

自定义规则示例：

```yaml
rules:
  - name: no-select-star
    message: "避免 SELECT *，明确列出字段"
    rule: |
      query.sql.contains("SELECT *")
```

## `sqlc verify` 说明

- **需要 sqlc cloud**：`sqlc verify` 将当前 schema 和 queries 发送到 sqlc cloud，验证新 schema 变更是否破坏现有查询
- **用途**：在部署 schema migration 前，确认生产查询不会失败
- **替代**：如无 cloud，用 `sqlc generate` + `sqlc vet` + 测试覆盖 schema drift

## drift 防线组合建议

| 条件 | 推荐链路 |
|------|----------|
| 有 sqlc cloud | `sqlc generate` + `sqlc vet` + `sqlc verify` + 测试 |
| 无 cloud | `sqlc generate` + `sqlc vet` + integration test 覆盖关键查询 |
| CI 最小 gate | `sqlc generate` + `go build ./...` + 生成产物 diff 检查 |
