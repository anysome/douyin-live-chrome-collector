---
name: go-error-handling
description: Go 错误处理模板。覆盖 error chain、errors.Is/As、fmt.Errorf、custom error types、sentinel errors、error wrapping、panic/recover 与错误语义设计。当用户提到 Go 错误处理、error wrapping、errors.Is/As、custom error、sentinel error、panic recover 时路由到此。
license: MIT
user-invocable: false
disable-model-invocation: false
---

# 符箓模板 · Go Error Handling

## 适用场景

| 场景 | 触发词 | 目标 |
|------|--------|------|
| 错误包装 | error wrapping、%w、error chain | 建立可追溯的错误链 |
| 错误判断 | errors.Is、errors.As、sentinel | 精确匹配与类型断言 |
| 自定义错误 | custom error、Error()、Unwrap() | 设计领域错误语义 |
| 异常恢复 | panic、recover、defer | 处理不可恢复状态 |

## 核心原则

```yaml
语义优先:
  - 错误携带足够上下文但不堆砌日志，类型表达业务语义
  - sentinel 用于判断，包装用于追溯
透明度:
  - %w 保留原错误类型，%v 断链
  - 错误链要可读、可测、可追踪，禁止吞错与假成功
边界:
  - package 内部用 sentinel，对外暴露稳定类型
  - 跨边界加上下文而非翻译错误，panic 仅限不可恢复状态
```

## Go 版本注意

- **Go 1.20+**：`errors.Join(err1, err2, ...)` 一次聚合多错误；与 `errgroup.Wait()` 配合收集并发任务错误
- **Go 1.13+**：`errors.Is` / `errors.As` / `errors.Unwrap` 是错误链判定标准方式，`%w` 包装保留类型链；泛型错误类型（Go 1.18+，如 `Result[T]`）需自实现，注意 `Is/As` 协议

## 协同技能

- `go-http-service`：HTTP 错误响应映射（400/401/403/404/409/500）
- `go-grpc-service`：gRPC status code 映射（codes.InvalidArgument/NotFound/PermissionDenied）
- `go-context`：context cancel 导致的错误包装与判断
- `go-observability`：错误指标（error rate、error type distribution）

## 标准 workflow

```text
1. 明确错误类型：sentinel、domain error、wrap 还是 panic
2. 设计错误语义：code、message、cause、retryable、temporary
3. 选择包装方式：fmt.Errorf(%w) 或自定义类型
4. 定义判断策略：errors.Is、errors.As 或 code 匹配
5. 决定处理方式：重试、降级、快速失败还是上报
6. 验证错误链可追溯、可测试、可观测
```

## 示例与参考

典型触发语句、推荐输入、输出骨架与常见误区见 [references/examples.md](references/examples.md)。类型对照、包装规则、判断策略与 panic/recover 的完整代码块见 [references/patterns.md](references/patterns.md)。

## 设计拆分

### 1. 先判错误类型

决策关键词：sentinel（可比较预定义）/ domain error（携带上下文）/ wrapped error（%w 保留链）/ panic（不可恢复）。四类的用途与示例对照见 patterns.md。

### 2. 错误包装规则

- 保留类型链一律用 `%w`，`%v` 会断链导致 Is/As 失效
- 多层包装从内到外逐层加上下文，不覆盖原始 cause
- 自定义类型实现 `Error()` + `Unwrap()` 才能参与错误链（正误对照代码见 patterns.md）

### 3. 错误判断策略

- 判断特定错误：`errors.Is`；提取特定类型：`errors.As`
- 临时/可重试：定义 `Temporary() bool` 接口，禁止 `strings.Contains` 式脆弱判断
- 聚合多错误：`errors.Join`（Go 1.20+）

### 4. Panic / Recover 边界

- panic 仅限：初始化失败、invariant 破坏、依赖缺失且无降级
- recover 必须配合 defer，只在 goroutine 创建者处执行
- recover 后必须记录并决定是否退出，不能静默续跑

## 检查清单

- [ ] 错误类型选择正确：sentinel/domain/wrapped
- [ ] 包装用 %w 保留类型（非 %v），错误链可追溯、可读、可测试
- [ ] 判断使用 Is/As，不是字符串匹配
- [ ] panic 仅用于真正不可恢复场景，跨边界错误有足够上下文
- [ ] 日志与错误不重复，错误携带核心信息

## 常见病灶

| 病灶 | 风险 | 修正方式 |
|------|------|----------|
| 用 %v 包装错误 | 断链，无法 Is/As | 改用 %w |
| 字符串匹配判断错误 | 脆弱、不可靠 | 用 sentinel + errors.Is |
| 吞掉错误 | 假成功、静默失败 | 至少记录原始错误 |
| panic 用于正常流程 / 类型过于细碎 | 调用者被迫 recover、判断复杂 | 改 error 返回、用 code 区分 |

## 输出模板

```text
【错误类型】sentinel / domain / wrapped / panic
【包装策略】%w 保留类型 / 自定义 Unwrap / 多层链
【判断方式】errors.Is / errors.As / code 匹配
【处理策略】重试 / 降级 / 快速失败 / 上报
【验证】错误链可追溯 / 测试覆盖 / 日志不重复
```
