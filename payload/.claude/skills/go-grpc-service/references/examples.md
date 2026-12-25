# Go gRPC Service 示例与参考

## 典型触发语句

- “帮吾设计一个 Go gRPC 服务，要求 interceptor、deadline 和错误码都稳。”
- “这个 proto 要支持后续演进，帮吾把字段和分页 token 设计清楚。”
- “streaming 一直有 goroutine 泄漏，帮吾梳理关闭条件和背压策略。”
- “给这个 gRPC 服务补 health check、auth metadata 和 tracing 链。”

## 推荐输入信息

开始执行前，最好提供：

- 服务目标、RPC 类型、消息结构与兼容约束
- 现有 proto、status code、metadata 约定
- 是否需要 auth、tenant、locale、trace 信息
- timeout / retry / streaming / health check 要求
- 当前 handler / service / repository 拆分情况
- 现有 observability、灰度与回归范围

## 示例输出骨架

```markdown
【服务契约】
- Service: OrderService
- RPC: CreateOrder(unary), WatchOrder(server stream)
- 兼容约束：保留字段号，新增字段只追加不复用

【分层】
- handler：proto 转换、status code 映射
- service：下单规则、库存校验、事务边界
- interceptor：auth、logging、tracing、recovery

【可靠性】
- deadline：客户端默认 3s
- metadata：`x-request-id`、`x-tenant-id`、`authorization`
- 错误码：参数错误 -> `InvalidArgument`，库存不足 -> `FailedPrecondition`

【运行性】
- unary：幂等请求 ID 防重复提交
- stream：客户端断开或 context done 即退出
- health：注册 `grpc.health.v1.Health`

【验证】
- happy path
- auth failure
- timeout / cancel
- stream close / reconnect
```

## 常见误区

- 把业务状态机写进 handler，导致协议层与业务层纠缠
- 没有 deadline，链路抖动时连接与 goroutine 堆积
- status code 乱用 `Unknown` / `Internal`，调用方无法稳定处理
- streaming 只有发送逻辑，没有关闭和背压策略
