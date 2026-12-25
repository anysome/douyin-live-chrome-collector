---
name: go-data-access
description: Go 数据访问模板。覆盖 database/sql、事务边界、连接池、SQL 组织、分页、幂等、GORM 边界与慢查询定位。当用户提到 Go 数据库开发、repository、事务、连接池、GORM、慢查询、分页时路由到此。
license: MIT
user-invocable: false
disable-model-invocation: false
---

# 符箓模板 · Go Data Access

## 适用场景

| 场景 | 触发词 | 目标 |
|------|--------|------|
| 原生 SQL | database/sql、query、scan、repository | 明确查询边界与错误处理 |
| 事务编排 | transaction、commit、rollback | 保证一致性与失败回滚 |
| ORM 边界 | GORM、model、migration | 控制 ORM 使用范围，避免业务外溢 |
| 性能排障 | 慢查询、连接池、N+1、索引 | 降低查询放大与连接争用 |

## 核心原则

```yaml
边界:
  - repository 层只负责数据访问，不承载业务状态机
  - 事务由 service 决定边界，repository 只接收 tx 或 executor
  - ORM 仅做加速开发，不替代 SQL 思维
一致性:
  - 写操作先明确幂等键与唯一约束
  - 事务失败必须可回滚并记录原因
  - 分页与排序必须稳定，防止结果漂移
性能:
  - 先看 SQL 与索引，再调连接池
  - 先收慢查询证据，再改 ORM/缓存策略
  - 防止 N+1、全表扫描、长事务
```

## 协同技能

- `go-error-handling`：数据库错误的包装、判断与重试策略
- `go-context`：query timeout、transaction deadline
- `go-observability`：慢查询 metrics、连接池监控

## 标准 workflow

```text
1. 明确数据模型、访问目标与一致性边界
2. 选择 database/sql / sqlx / GORM 等实现方式
3. 定义 repository 接口、事务入口与错误语义
4. 设计 SQL、索引、分页、排序与幂等策略
5. 验证连接池、超时、重试与慢查询观测
6. 区分业务逻辑与数据访问实现边界
7. 回归测试 happy path、冲突、超时、回滚路径
```

## 示例与参考

典型触发语句、推荐输入、输出骨架与常见误区见 [references/examples.md](references/examples.md)。事务分层表、SQL/ORM 边界、连接池清单与 `sql.Null[T]` 代码见 [references/patterns.md](references/patterns.md)。

## 设计拆分

### 1. 先锁数据访问边界

先回答：`database/sql` 还是 GORM（为什么）/ repository 是否按聚合根拆 / 事务由谁开启提交回滚 / 写操作是否需幂等键或乐观锁 / 分页用游标还是偏移量。

### 2. 事务与执行器设计

- 分层归属：service 开事务、repository 执行、model 载数据（三层职责/禁止对照见 patterns.md）
- 事务内只做必要写入与读校验，长事务拆批或前移校验
- 重试只对可重试错误生效，不盲目包装全部错误

### 3. SQL 与 ORM 边界

- 复杂查询优先显式 SQL，GORM 只做标准 CRUD 与迁移辅助
- 查询必须能解释索引命中、排序字段、分页稳定性
- 对外筛选条件走白名单，防止任意查询放大

### 4. 连接池与慢查询

- 池参数：`MaxOpenConns` / `MaxIdleConns` / `ConnMaxLifetime`
- query timeout / context deadline 必配
- 先收慢查询阈值、采样与 SQL 指纹，再判连接争用与锁等待
- Go 1.22+ `sql.Null[T]` 泛型 NULL 类型，代码见 patterns.md

## 检查清单

- [ ] repository、service、事务边界已明确
- [ ] 写路径幂等、唯一约束或冲突处理已定义
- [ ] 分页、排序、筛选字段具备稳定语义
- [ ] 复杂查询已检查索引与慢查询风险
- [ ] 连接池、超时、重试策略已配置
- [ ] GORM 与原生 SQL 的职责边界已说明

## 常见病灶

| 病灶 | 风险 | 修正方式 |
|------|------|----------|
| repository 偷开事务 | 事务边界混乱 | 由 service 统一管理 tx |
| GORM 链式调用过长 | 查询不可控 | 复杂场景改显式 SQL |
| offset 分页无稳定排序 | 翻页重复/遗漏 | 固定排序键或改 cursor |
| 只调连接池不查 SQL | 掩盖根因 | 先查慢查询与索引 |

## 输出模板

```text
【数据访问目标】查询 / 写入 / 事务编排 / 分页
【边界】repository / service / tx 归属
【实现】database/sql / GORM / 混合方案
【风险】慢查询、长事务、连接池、幂等冲突
【验证】happy path + 超时 + 回滚 + 慢查询观察
```
