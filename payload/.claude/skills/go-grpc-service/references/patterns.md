# Go gRPC Service 分层与模式参考

## Handler / Service / Interceptor 分层

| 层 | 职责 | 禁止 |
|----|------|------|
| handler | proto <-> 领域对象转换，调用 service | 直接塞复杂业务状态机 |
| service | 业务规则、事务、一致性 | 拼 metadata 或 status 细节 |
| interceptor | 鉴权、日志、trace、metrics、recovery（日志字段由 `go-observability` 约束） | 混入核心业务逻辑 |

## Interceptor 链推荐顺序

从外到内典型顺序：`recovery` → `logging` → `tracing` → `metrics` → `auth` → `rate limit` → `业务 handler`。

- recovery 放最外层，保证任何 panic 都能转成 `codes.Internal` 而非直接杀连接
- logging / tracing 早于业务，保证请求全程可观测（日志字段由 `go-observability` 约束）
- auth / rate limit 在业务之前完成准入判断，避免无谓工作

## 错误码映射表

| 业务语义 | gRPC status code |
|----------|------------------|
| 参数非法 | `codes.InvalidArgument` |
| 资源不存在 | `codes.NotFound` |
| 无权限 | `codes.PermissionDenied` |
| 前置条件不满足（如库存不足） | `codes.FailedPrecondition` |
| 重复请求 / 冲突 | `codes.AlreadyExists` / `codes.Aborted` |
| 客户端取消 | `codes.Canceled` |
| 超时 | `codes.DeadlineExceeded` |
| 未分类内部错误 | `codes.Internal`（应尽量避免直接返回 `Unknown`） |

## Metadata 键约定

- `x-request-id`：全链路追踪 ID，interceptor 注入并透传
- `x-tenant-id`：多租户隔离键
- `authorization`：鉴权凭证，auth interceptor 消费
- `x-locale`：国际化语言标识
- 约定作用域：入站校验，出站清洗，禁止把内部键透传给下游第三方

## 常见病灶

| 病灶 | 风险 | 修正方式 |
|------|------|----------|
| handler 过厚 | 协议与业务耦合 | 业务下沉到 service |
| deadline 缺失 | 级联超时与资源泄漏 | 调用链统一 deadline |
| metadata 乱用 | 鉴权与 trace 混乱 | 约定键名与作用域 |
| streaming 无关闭语义 | goroutine / 连接泄漏 | 明确退出与背压策略 |
