# Go Concurrency 模式参考

## 常用并发工具

| 工具 | 作用 | 禁忌 |
|------|------|------|
| `context.Context` | 取消、超时、链路透传 | 当作万能参数包 |
| `sync.WaitGroup` | 等待 goroutine 收束 | 忘记 `Done()` |
| `channel` | 事件/结果传递 | 无边界缓冲或双向混用 |
| `sync.Mutex/RWMutex` | 保护共享状态 | 锁范围过大 |
| `errgroup` | 并发任务 + 错误传播 | 忽略子任务资源释放 |
| `sync.Once` / `OnceValue` | 惰性单次初始化 | 用于需重复执行的逻辑 |
| `semaphore.Weighted` | 限制并发资源占用 | 忘记 Release 导致死锁 |

## 并发模型选型

| 模型 | 适用 | 关键约束 |
|------|------|----------|
| pipeline | 分阶段流式处理 | 每阶段可回压，明确关闭传播 |
| worker pool | 批量任务 + 限并发 | 先有背压，再谈吞吐 |
| fan-out / fan-in | 一源多并行 + 结果汇聚 | 汇聚端负责收敛与错误聚合 |
| actor-like | 状态隔离 + 消息驱动 | 单 goroutine 持有状态，外部只发消息 |

## Channel 关闭铁律

- 唯一关闭者原则：channel 由生产者关闭，消费者只读不关
- 多生产者场景：用 `sync.WaitGroup` 等所有生产者退出后，由协调 goroutine 统一关闭
- 关闭已关闭的 channel 会 panic；向已关闭 channel 发送会 panic
- 用 `for v := range ch` 消费，channel 关闭后循环自动结束

## 常见病灶

| 病灶 | 风险 | 修正方式 |
|------|------|----------|
| goroutine 只启动不回收 | 泄漏、退出不干净 | 引入 context + WaitGroup |
| 多方都可能 close channel | panic | 明确唯一关闭者 |
| 共享 map 无保护 | data race | 加锁或串行化访问 |
| 并发数按感觉拍 | 下游雪崩 | 依据容量限额与压测设上限 |
| for-loop 变量共享（Go < 1.22） | data race / 值错乱 | 用临时变量或 Go 1.22+ 直接捕获 |
