# Go Performance 示例与参考

## 典型触发语句

- “这个 Go 服务 CPU 跑满了，帮吾用 pprof 找一下热点。”
- “内存一直涨、GC 频繁，是不是有对象逃逸到堆上了？”
- “帮吾给这段热函数写 benchmark，优化后用 benchstat 证明有收益。”
- “容器里老 OOM，GOGC 和 GOMEMLIMIT 该怎么配？”
- “这段代码 allocs/op 太高，怎么减少分配？”
- “火焰图看不懂，帮吾定位最耗时的调用路径。”

## 推荐输入信息

开始执行前，最好提供：

- 瓶颈现象：CPU 高 / 内存涨 / 延迟高 / GC 频繁 / OOM，哪一类
- 现有指标：`ns/op`、`B/op`、`allocs/op`、内存占用、GC 频率、P99 延迟
- 已有的 profile 文件或 pprof 端点是否可采集
- 是否已有 benchmark 基线，热点函数在哪个包
- 部署环境：容器 memory limit、Go 版本、是否可用 PGO
- 优化约束：可读性底线、是否允许 unsafe、是否允许引第三方库

## 示例输出骨架

```markdown
【基线】
- BenchmarkEncode: 1200 ns/op, 512 B/op, 8 allocs/op（-count=10）

【定位】
- pprof CPU profile：json.Marshal 占 62%
- pprof alloc heap：encodeState 分配占 45%

【根因】
- 逃逸分析确认：每次调用新建 encoder，buffer 逃逸到堆
- 高频小对象分配 → GC 压力，反映在 alloc profile

【优化】
- 引入 sync.Pool 复用 encoder buffer（取出 Reset，用完 Put）
- 预分配输出切片容量，消除 append 扩容拷贝

【验证】
- benchstat old.txt new.txt:
  - ns/op   -38% (p=0.000)
  - B/op    -75%
  - allocs/op 8 → 2
- 无功能回归，单测全绿
```

## 常见误区

- **无基线就优化**：没先跑 benchmark，改完不知道有没有收益，甚至是负优化——先建基线。
- **凭感觉找热点**：主观猜测“这里肯定慢”，结果优化到冷路径。必须以 pprof 数据为准。
- **优化冷路径**：把精力花在调用极少的代码上，收益微乎其微却牺牲了可读性。
- **`sync.Pool` 误用**：放有状态对象或忘记 `Reset`，导致跨请求数据污染；或当持久缓存用（GC 会清空）。
- **过度使用 unsafe**：为省一点拷贝滥用 `unsafe`，破坏 string 不可变约束引入难查的内存 bug。
- **GOGC 一刀切**：盲目调 `GOGC=off` 却不设 `GOMEMLIMIT`，容器内直接 OOM。
- **benchmark 样本不足**：`-count=1` 就下结论，波动被当成收益。`benchstat` 需要多组样本看 p 值。
- **忽略内联损失**：热路径关键小函数因加了 `defer` 或函数体过大失去内联资格，白白多了调用开销。
```

## 快速判断树

```text
现象是什么？
├─ CPU 高      → pprof CPU profile → top/list 找热函数 → 看是否可减少计算/装箱/反射
├─ 内存涨/GC 频繁 → pprof alloc heap + 逃逸分析 → sync.Pool / 预分配 / 减拷贝
├─ 内存不降/疑似泄漏 → pprof inuse heap + goroutine profile → 找存活对象与泄漏点
├─ 延迟毛刺    → go tool trace → 看 GC STW / 调度 / 锁阻塞
└─ 容器 OOM    → GOMEMLIMIT 设为 limit 90% + GODEBUG=gctrace 观察
```
