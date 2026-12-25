# 泛型管道 Pipe[T]

`Pipe[T]` 是类型安全的点对点/多播管道，避免 `any` 的类型断言。适合已知消息类型的强类型场景。

## 构造

```go
p := eventbus.NewPipe[OrderEvent]()                            // 无缓冲，默认超时
p := eventbus.NewBufferedPipe[OrderEvent](256)                 // 带缓冲
p := eventbus.NewPipeWithTimeout[OrderEvent](3 * time.Second)  // 自定超时
p := eventbus.NewBufferedPipeWithTimeout[OrderEvent](256, 3*time.Second)
```

## 订阅与发布

```go
type Handler[T any] func(payload T)

err := p.Subscribe(func(o OrderEvent) { handle(o) })
err := p.SubscribeWithPriority(handler, 10)
err := p.SubscribeOnce(handler)
err := p.SubscribeOnceWithPriority(handler, 10)

p.Publish(order)          // 类型安全，无需断言
p.PublishSync(order)
```

## 响应式管道

```go
type PipeResponseHandler[T any] func(payload T) (any, error)

cancel, err := p.SubscribeWithResponse(func(o OrderEvent) (any, error) {
	return process(o), nil
})
defer cancel()   // 返回 PipeResponseCancel 句柄，用于精确取消该响应订阅
```

响应式管道还有 `SubscribeWithResponseContext*` 系列（带 ctx）。

## ⚠️ 生命周期与泄漏

- **Pipe 没有 Close 方法**。每个 Pipe 背后挂在全局 registry 上，有一个带清理 ticker 的 bridge 协程，仅在该 bridge 空闲（无订阅者）被回收时才停止。
- **不要按请求/会话 `NewPipe` 并长期持有引用**：只要 pipe 仍被引用或仍有订阅，其清理协程与 ticker 常驻，高频创建会累积 goroutine。
- 推荐：把 Pipe 作为**长生命周期的单例/字段**复用，而不是每次操作新建。

## 类型断言注意

Pipe 底层经 `any` 总线桥接。若 payload 实际类型与 `T` 不符，分发时类型断言失败会被**静默跳过**（无日志无错误）——确保发布类型与订阅 `T` 严格一致，跨类型时消息会"消失"且难排查。

## 何时用 Pipe vs EventBus

- **Pipe[T]**：单一强类型消息流、点对点/多播、想要编译期类型安全。
- **EventBus**：多 topic、通配符路由、跨类型 payload、需要请求-响应聚合/分组/桥接。
