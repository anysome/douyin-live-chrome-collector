---
name: go-performance
description: Go 性能优化模板。覆盖逃逸分析、内存优化、GC 调优、benchmark 驱动优化、pprof 深度诊断、热路径优化。当用户提到 Go 性能优化、逃逸分析、内存优化、GC 调优、GOMEMLIMIT、benchmark、pprof、火焰图、性能瓶颈时路由到此。
license: MIT
user-invocable: false
disable-model-invocation: false
---

# 符箓模板 · Go Performance

## 适用场景

| 场景 | 触发词 | 目标 |
|------|--------|------|
| 定位瓶颈 | 慢、CPU 高、pprof、火焰图 | 用数据找到真正的热点，不猜 |
| 降内存/GC 压力 | 内存高、GC 频繁、GOMEMLIMIT、逃逸 | 减少分配与堆压力，稳住 GC |
| 热路径优化 | benchmark、内联、热函数 | 在被证明的热路径上做针对性优化 |

## 核心原则

```yaml
先测量再优化:
  - 一切优化以 benchmark / pprof 数据为准，禁止凭感觉
  - 优化前先建基线，优化后用 benchstat 证明有收益
只打热路径:
  - 只优化被 profile 证明的热点，冷路径不动
  - 优先可读性，性能改动必须有据可依
减分配是关键:
  - 大多数 Go 性能问题根源是堆分配与 GC 压力
  - 逃逸分析 + -benchmem 是排查分配的第一工具
```

## Go 版本注意

- **1.19+**：`GOMEMLIMIT` 软内存上限，容器内配合 `GOGC=off` 控内存更稳
- **1.21+**：PGO（profile-guided optimization），用生产 profile 指导编译期内联

## 协同技能

- `go-observability`：pprof / trace 采集端点接线（本技能只讲用法与诊断）
- `go-concurrency`：并发相关的锁竞争、goroutine 泄漏优化
- `go-testing`：benchmark 编写、`testing.B` 规范与回归门禁

## 标准 workflow

```text
1. 写 benchmark 建立基线（-benchmem 记录 ns/op、B/op、allocs/op）
2. pprof 采集定位热点（CPU / heap / mutex / block）
3. 逃逸分析看分配来源（-gcflags=-m）
4. 针对热点做优化（减分配 / 复用 / 对齐 / 减拷贝）
5. 重跑 benchmark，benchstat 对比新旧，确认有统计显著收益
```

## 设计拆分

问题清单在此，命令与代码见 [references/patterns.md](references/patterns.md)。

1. **逃逸分析**：`-gcflags=-m` 看变量逃逸到堆的原因（返回指针、闭包捕获、接口装箱、切片扩容），栈分配零 GC 成本，优先让对象留栈。
2. **内存优化**：`sync.Pool` 复用临时大对象、切片/map 预分配容量、struct 字段按大小降序排列减 padding、传值 vs 传指针权衡、避免不必要 `[]byte`↔`string` 拷贝。
3. **GC 调优**：`GOGC`（默认 100，调高减 GC 频率换内存）、`GOMEMLIMIT`（软上限防 OOM），容器内两者配合使用。
4. **benchmark 驱动**：`testing.B` + `b.ReportAllocs()` + `-benchmem`，`b.ResetTimer()` 排除准备开销，`benchstat` 做多次采样统计对比。
5. **pprof 深度**：CPU / heap（inuse vs alloc）/ goroutine / mutex / block / trace 六类 profile 各自诊断场景，`go tool pprof` 火焰图与 `-diff_base` 对比。
6. **热路径优化**：消除接口装箱、观察内联决策（`-gcflags=-m` 看 inline）、利用边界检查消除（BCE）、减少反射与 `interface{}`。

## 检查清单

- [ ] 优化前已有 benchmark 基线（含 allocs/op）
- [ ] 热点由 pprof 数据证明，非主观判断
- [ ] 逃逸分析已确认分配来源
- [ ] 优化后用 benchstat 证明收益且无回归
- [ ] GC 参数（GOGC/GOMEMLIMIT）与部署环境匹配
- [ ] 未牺牲可读性去优化冷路径

## 常见病灶

| 病灶 | 风险 | 修正方式 |
|------|------|----------|
| 过早优化 | 浪费工时、代码变丑 | 先跑 profile，用数据说话 |
| 无基线优化 | 无法证明有没有收益 | 先建 benchmark 基线再动手 |
| 凭感觉找热点 | 优化到冷路径，白费力 | pprof 定位真实热点 |
| `sync.Pool` 误用 | 存有状态对象致数据污染 | 只放无状态临时对象，取出必重置 |

## 输出模板

```text
【基线】benchmark 数据：ns/op / B/op / allocs/op
【定位】pprof 热点：函数 + 占比 + profile 类型
【根因】逃逸/分配/锁竞争/GC 来源分析
【优化】具体改动 + 为什么减少了开销
【验证】benchstat 新旧对比，收益 + 无回归
```
