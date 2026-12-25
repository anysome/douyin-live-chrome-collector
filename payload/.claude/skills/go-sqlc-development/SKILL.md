---
name: go-sqlc-development
description: Go + sqlc 开发模板。覆盖 SQL-first 数据访问、sqlc 配置、query annotations、transactions、type overrides、vet/verify、schema drift 与 CI。当用户提到 sqlc、Go 数据访问、query.sql、schema.sql、sqlc.yaml、generated queries、WithTx、overrides、sqlc vet、sqlc verify 时路由到此。
license: MIT
user-invocable: false
disable-model-invocation: false
---

# 符箓模板 · sqlc Go Development

## 适用场景

| 场景                 | 触发词                                            | 目标                                        |
| -------------------- | ------------------------------------------------- | ------------------------------------------- |
| 初次接入 `sqlc`      | sqlc、sqlc.yaml、schema.sql、query.sql            | 快速搭建 SQL → generated Go code 的最小闭环 |
| 日常 Go 数据访问开发 | repository、Queries、generated code、WithTx       | 明确 query、transaction 与调用边界          |
| schema / query 变更  | migration、schema drift、verify、vet              | 防止生成代码与数据库模型漂移                |
| 类型与方言治理       | overrides、nullable、pgx、database/sql            | 统一 NULL 语义、driver 与类型映射           |
| 性能与安全收敛       | prepared queries、copyfrom、EXPLAIN、unsafe query | 提升吞吐、减少手写样板与参数绑定风险        |

## 核心原则

```yaml
SQL-first:
  - 先写可解释、可验证的 SQL 再生成 Go；query 命名/注解/schema 可追踪
  - 复杂查询优先显式 SQL，不把 sqlc 扭成 ORM 或 query builder
边界:
  - generated code 负责 type-safe 执行，不承载业务状态机
  - service 决定 transaction 边界，repository/Queries 负责执行与扫描
安全:
  - 禁止手写字符串拼接构造 unsafe SQL；参数/NULL/override 策略团队统一
  - schema drift 必须用 generate/vet/verify/测试链提前暴露
效率:
  - 优先用 annotations、macros、WithTx、overrides 减少样板代码
```

## Go 版本注意

- **Go 1.22+**：pgx/v5 已适配泛型 `sql.Null[T]`，overrides 不必手写 `pgtype` 包装
- **Go 1.21+**：`Querier` 接口可配 `slices.Collect` 实现 batch query 流式消费
- **Go 1.18+**：`WithTx[Q Querier]` 泛型版本需此版本；生成标签是普通 string，`encoding/json` 不冲突

## 协同技能

- `go-data-access`：repository 边界、事务归属、连接池、慢查询
- `go-testing`：generated code 测试、integration test、回归策略
- `go-error-handling`：SQL 错误包装、NULL 处理

## 标准 workflow

```text
1. 确认 engine、driver、schema 输入、query 目录与 generated code 输出位置
2. 设计 query ownership、命名规范、返回注解与 transaction 边界
3. 编写 schema.sql / query.sql，校准 sqlc.yaml，运行 sqlc generate 核对产物
4. 在 repository/service 接入 generated code，明确 WithTx、context、timeout、错误语义
5. 回归 generate、build、测试、schema drift 校验，确认产物与调用侧同步
```

## 示例与参考

- 配置基线 / guardrails / NULL / override 策略 → [config-and-guards.md](references/config-and-guards.md)；四步实战配置流 → [quickstart.md](references/quickstart.md)
- `sqlc vet` CEL 规则与 `sqlc verify` 说明 → [vet-rules.md](references/vet-rules.md)
- 提示词模板、输出骨架、常见误区 → [examples.md](references/examples.md)

## 设计拆分

### 1. 先问清楚（接手前先答这几问）

- engine（`postgresql`/`mysql`/`sqlite`）+ driver（`pgx/v5`/`pgx/v4`/`database/sql`）
- 生成代码落哪个包/目录，是否纳入版本控制
- transaction 由谁开启，`WithTx` 在哪一层；NULL 语义用指针 / `sql.Null*` / `pgtype` / override
- query 是否需要 batch、`copyfrom`、prepared queries、多引擎；schema 是否已有 migration + `vet`/`verify`
- 本次任务是「新接入」「新增 query」「修 drift」「调性能」还是「排障」

### 2. 实战决策顺序（大纲，细节见 quickstart.md）

1. **先定配置，不先改生成结果**：核对 v2 格式、schema/queries 路径、`gen.go` 选项、strict 检查
2. **先定 query contract，再接业务层**：选对 annotation（`:one`/`:many`/`:exec`/`:copyfrom`/`:batch*`），命名表达意图，用 `sqlc.arg`/`sqlc.embed`
3. **先定 transaction 边界，再谈 repository**：Queries 只执行扫描，事务归 service，用 generated `WithTx`
4. **先定 drift 防线，再做 schema 演进**：schema 来源清晰，改动后重生成 + build + test，`vet`/`verify` 兜底

## 检查清单

- [ ] config、schema、queries、out、package、driver 已对齐
- [ ] query annotations 与命名已表达稳定 contract，接入边界不复制扫描逻辑
- [ ] transaction / `WithTx` 归属清晰
- [ ] NULL / overrides / driver 差异策略已统一
- [ ] schema drift 有 generate/build/test/vet/verify 防线
- [ ] 动态查询与批量场景有明确策略，不靠字符串拼接；generated file 改动可审

## 常见病灶

| 病灶                          | 风险                       | 修正方式                            |
| ----------------------------- | -------------------------- | ----------------------------------- |
| 手写字符串拼接动态 SQL        | 注入风险、参数错位、不可测 | 拆查询、命名参数或使用 SQL 宏       |
| 在 generated 文件里写业务逻辑 | 下次 generate 被覆盖       | 业务逻辑放到 repository/service     |
| transaction 藏在 repository   | 一致性边界混乱             | 由 service 显式控制 `WithTx`        |
| schema 改了不重跑 generate    | 编译错误、扫描异常         | generate/vet/verify 纳入变更流程    |
| 把 sqlc 当 ORM 使用           | 查询表达失控、边界模糊     | 保持 SQL-first，复杂逻辑回显式 SQL  |
| NULL 策略混乱 / `:copyfrom` 缺 sql_driver / v1 遗留 | 序列化失控 / 生成失败 | 详见 [examples.md](references/examples.md) |

## 输出模板

```text
【sqlc 输入】engine / driver / schema / queries / config path
【生成策略】package / out / emit_* / overrides / annotations
【接入边界】Queries / repository / service / transaction
【风险】schema drift / NULL 语义 / dynamic query / driver 差异 / CI 缺口
【验证】sqlc generate + go build + targeted tests + vet/verify(如适用)
```
