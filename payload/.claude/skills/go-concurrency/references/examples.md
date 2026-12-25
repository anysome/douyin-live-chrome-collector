# Go Concurrency 示例与参考

## 典型触发语句

- “这段 Go 代码想并发跑多个下游调用，帮吾设计 worker pool。”
- “goroutine 越跑越多，怀疑泄漏，帮吾找收敛路径。”
- “channel 一直卡住，帮吾判断是关闭策略错了还是消费者没收。”
- “这个任务适合 fan-out/fan-in 还是单 worker pipeline？”

## 推荐输入信息

开始执行前，最好提供：

- 任务类型：CPU / IO / pipeline / batch
- 并发目标：提吞吐、降延迟或降低阻塞
- 下游依赖：DB、RPC、文件、消息队列
- 当前 timeout、限流、连接池与容量约束
- 现有 goroutine / channel 结构
- 已观测症状：死锁、泄漏、race、阻塞、雪崩

## 示例输出骨架

```markdown
【并发模型】
- 类型：worker pool
- 任务：并发拉取 20 个外部接口

【生命周期】
- 创建者：dispatcher
- cancel：上游 request context
- channel 关闭者：producer
- result 收敛：collector

【约束】
- 并发数：8
- timeout：2s
- 背压：jobs channel size=32

【风险】
- 下游限额 10 QPS
- goroutine 泄漏风险在超时分支

【验证】
- `go test -race`
- 超时场景
- 下游部分失败场景
```

## 常见误区

- 还没定义退出路径就先起 goroutine
- channel 关闭责任不清，导致 panic 或永不结束
- 并发度只看 CPU，不看下游容量
- 用锁硬顶本可用消息传递解决的问题
