# sqlc Go Development Config and Guards

## 1. 配置基线

优先围绕当前项目已有 `sqlc.yaml` / `sqlc.yml` / `sqlc.json` 校准，不要硬套某个历史版本示例。

至少核对：

- `version`：项目用的是 v1 还是 v2
- `engine`：`postgresql` / `mysql` / `sqlite`
- `schema`：单文件、目录还是多路径输入
- `queries`：单文件、目录还是多路径输入
- `gen.go.package` / `out`：生成代码包名与输出目录
- `sql_package`：当前项目选择的 Go driver 适配模式
- `rules` / `analyzer` / `database`：是否需要 `vet`、analysis 或连接数据库做校验

推荐思路：

- 新项目先从单一 engine、单一包开始
- 多 engine / 多 package 仅在项目真的需要时启用
- generated 目录命名稳定，避免频繁迁移 import path

## 2. 驱动与执行器选择

优先判断：

- `pgx/v5`：适合 PostgreSQL 深度能力、batch、`copyfrom`、`pgx` transaction
- `pgx/v4`：老项目兼容场景
- `database/sql`：跨 driver 通用风格，适合已有标准库封装

守则：

- 不同 driver 会影响 generated 接口与 transaction 用法
- `:copyfrom`、batch 注解存在 driver / engine 限制，先看当前项目是否支持
- driver 一旦确定，优先保持全项目一致，不要混搭出多套 transaction 心智模型

## 3. Go 生成选项

常用选项按需开启：

- `emit_interface`：便于测试、mock、依赖注入
- `emit_json_tags`：结构体需要直接参与 JSON 编解码时使用
- `emit_db_tags`：需要 db tag 时使用
- `emit_empty_slices`：减少 `nil` slice 分支处理
- `emit_prepared_queries`：适合重复执行高频查询，但要结合连接与实际收益评估
- `query_parameter_limit`：限制函数直接参数个数，必要时统一生成参数 struct
- `rename`：解决字段/方法命名不理想
- `overrides`：统一自定义 Go 类型映射

守则：

- 不因“看起来高级”而把全部 `emit_*` 打开
- 选项变化会影响 generated API，改之前先看调用面影响
- 对生成文件名、自定义输出选项的改动，要考虑 import path 与 reviewer 成本

## 4. Query annotations 与 macros

常用注解：

- `:one`：单行
- `:many`：多行
- `:exec`：执行无返回
- `:execrows`：返回影响行数
- `:execresult`：需要拿 driver result 时使用
- `:copyfrom`：批量写入优化，受 driver/engine 限制
- batch 注解：仅在相关 driver/engine 组合支持时使用

常用宏：

- `sqlc.arg(name)`：命名参数
- `sqlc.narg(name)`：显式 nullable 参数
- `sqlc.embed(table)`：复用 model 结构，减少手动列展开
- `sqlc.slice(...)`：部分 driver 场景下处理切片参数

守则：

- query 名要表达业务语义，如 `GetActiveUsersByOrg`
- 参数命名优先清晰，不让 AI/人类都靠位置硬猜
- 不稳定/复杂查询先追求 contract 清晰，再考虑“更短”

## 5. Transaction 设计

推荐模式：

- `Queries` 作为 executor 封装
- 事务在 service 或显式 unit-of-work 层开启
- 用 generated `WithTx` 绑定 transaction，再调用同一组 generated methods

守则：

- repository 不要悄悄 `Begin` / `Commit`
- 同一业务事务里的 query 要共享同一个 tx
- 事务里避免长时间外部调用，减少锁持有与回滚复杂度

## 6. NULL 与类型覆盖策略

先统一团队约定，再批量执行：

- 指针：调用体验直观，但要防大量 nil 分支
- `sql.Null*`：标准库兼容，但业务代码冗长
- `pgtype` / driver type：更贴近特定 driver 能力
- `overrides`：适合统一 `uuid`、`jsonb`、`timestamptz`、自定义类型

守则：

- `column` override 优先级高于 `db_type` override
- nullable 与 non-nullable override 往往要分开配置
- 先确认 schema 中真实列类型，不要写与列语义不匹配的 override 示例

## 7. Dynamic query 策略

优先级从高到低：

1. 拆成多个稳定 query
2. 用 NULL guard / 布尔条件 / 宏收敛可选筛选
3. 对排序字段使用白名单映射
4. 最后才考虑有限的运行时拼接，并保持强约束

禁止：

- 直接把用户输入拼进 SQL
- 把 `sqlc` 当通用 query builder 使用
- 为“少写几行”牺牲 query 可解释性与可验证性

## 8. 性能 guardrails

至少关注：

- 高频 query 是否适合 prepared queries
- PostgreSQL 批量写是否适合 `:copyfrom`
- 是否存在循环查询、N+1、重复 round-trip
- 是否需要 `EXPLAIN` / `EXPLAIN ANALYZE` 驱动索引与 SQL 优化
- generated API 是否导致不必要的大对象拷贝或 scan 放大

守则：

- 先优化 SQL 与索引，再谈缓存或重写整层抽象
- 先看实际慢查询证据，不盲开 `emit_prepared_queries`
- query 返回列只拿需要的字段，不滥用 `SELECT *`

## 9. 安全 guardrails

必须避免：

- unsafe string interpolation
- 未审计的动态排序/过滤字段注入
- 将 secrets 写入 config 示例或测试数据
- 生成代码中混入手写敏感逻辑

必须做到：

- SQL 参数绑定优先
- 查询输入做白名单/结构化约束
- schema/query/generated diff 可审计
- 涉及安全敏感表时补充 reviewer / verify-security 检查

## 10. CI / verify / vet / drift 防线

建议最小 gate：

```text
sqlc generate
go build ./...
targeted go test ./...
```

如项目支持，再增加：

- `sqlc vet`：查询规则、准备/分析类问题
- `sqlc verify`：在 schema 变更前后检查 query 兼容性
- migration 与 generated code 的同 PR/同变更集收敛

守则：

- 不把 `vet` / `verify` 写成永远正确的“固定命令神谕”，要按当前项目版本与环境校准
- CI 里至少要暴露 generate 后是否产生 diff
- schema 变更必须说明是否会破坏现有 generated API

## 11. 推荐验证顺序

```text
1. 检查 config、schema、queries 路径
2. 运行 sqlc generate
3. 检查 generated diff 是否符合预期
4. 运行 go build ./...
5. 跑受影响 repository/service tests
6. 如涉及 schema 变更，再跑 vet/verify 或数据库集成校验
```

## 12. 何时升级为协同技能问题

- repository 边界混乱、长事务、连接池问题 → `go-data-access`
- 测试分层、mock、integration 回归 → `go-testing`
- pipeline、cache、生成校验、发布门禁 → `go-devops-ci`
- migration、回填、上线顺序、回滚 → `database-change`
- 大规模 generated diff / 设计变更 → `verify-change` + `verify-quality`
- 注入风险、敏感数据、危险模式 → `verify-security`
