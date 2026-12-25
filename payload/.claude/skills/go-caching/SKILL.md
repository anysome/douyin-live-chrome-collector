---
name: go-caching
description: Go 缓存策略模板。覆盖本地缓存(ristretto/LRU)、分布式缓存(Redis)、缓存模式(cache-aside/write-through)、失效策略、缓存穿透/击穿/雪崩、缓存一致性。当用户提到 Go 缓存、Redis、go-redis、本地缓存、LRU、cache-aside、缓存穿透、击穿、雪崩、singleflight、缓存一致性时路由到此。
license: MIT
user-invocable: false
disable-model-invocation: false
---

# 符箓模板 · Go Caching

## 适用场景

| 场景 | 触发词 | 目标 |
|------|--------|------|
| 热点数据加速 | 本地缓存、LRU、ristretto | 高频只读数据进程内命中，压低延迟 |
| 降 DB 压力 | cache-aside、read-through | 回源前先查缓存，削读放大 |
| 分布式共享 | Redis、go-redis、多级缓存 | 跨实例共享缓存状态与失效信号 |
| 抗击穿抗雪崩 | 穿透、击穿、雪崩、singleflight | 保护回源路径，避免缓存故障压垮 DB |

## 核心原则

```yaml
定位:
  - 缓存是优化手段，不是真理源；DB 才是最终一致的权威
  - 失效比写入难：读写缓存都简单，难在何时让它过期
  - 一致性与性能是权衡：越强一致越贵，按业务容忍度选点
可靠性:
  - 任何缓存项必须有 TTL 兜底，禁止无限期驻留
  - 回源路径要有并发收敛（singleflight）与降级，缓存故障不放大成 DB 雪崩
可维护性:
  - 键命名带版本/前缀便于批量失效；序列化格式统一防跨语言乱码
```

## 协同技能

- `go-data-access`：缓存回源到 DB、事务与索引边界
- `darkit-kv`：EdgeOne Pages KV / 通用 TTL store 存储库
- `go-concurrency`：`singleflight` 回源收敛、goroutine 安全

## 标准 workflow

```text
1. 选层级：本地(进程内) / 分布式(Redis) / 多级(L1 本地 + L2 Redis)
2. 选模式：cache-aside / read-through / write-through / write-behind
3. 定失效：TTL 兜底 + 主动删除 / 版本键，估算内存与命中率
4. 防三大问题 + 保一致性：穿透/击穿/雪崩各设防线，先更 DB 后删 / 延迟双删
5. 验证：命中率、过期、并发回源、故障降级、一致性时序
```

## 示例与参考

典型触发语句、推荐输入、输出骨架与常见误区见 [references/examples.md](references/examples.md)。ristretto/LRU 本地缓存、go-redis cache-aside、singleflight、布隆过滤器、延迟双删、随机 TTL 代码见 [references/patterns.md](references/patterns.md)。

## 设计拆分

### 1. 本地缓存

`sync.Map` 适合读多写少、键有限、无需 TTL/淘汰的简单场景；需要 TTL 与容量淘汰用 `ristretto`（TinyLFU、按成本淘汰）或 `hashicorp/golang-lru`（LRU/2Q）。泛型容器需 Go 1.18+，代码见 patterns.md。

### 2. 分布式缓存

`go-redis` 统一连接池（`PoolSize`/超时），批量用 `Pipeline`/`MGet` 降 RTT，所有调用带 `context` 与 timeout。序列化格式固定，防跨语言乱码。

### 3. 缓存模式

- cache-aside（旁路，最常用）：应用查缓存，miss 回源再回填
- read-through：缓存层代理回源，应用只面向缓存
- write-through：写时同步落缓存与 DB，读一致但写慢
- write-behind：先写缓存异步刷 DB，写快但可能丢数据

### 4. 失效策略

TTL 兜底（必备）+ 主动删除（写后失效）+ 版本键（改前缀批量作废），TTL 叠加随机抖动防同时过期。

### 5. 三大问题

- 穿透（查不存在的键）：布隆过滤器前置 / 缓存空值短 TTL
- 击穿（热点键过期瞬间并发回源）：`singleflight` 收敛 / 逻辑过期
- 雪崩（大量键同时失效或 Redis 宕）：随机 TTL / 多级缓存 / 熔断降级

### 6. 缓存一致性

先更 DB 后删缓存（非更新缓存）；删除失败要重试。强一致场景用延迟双删：更 DB 前删一次、更 DB 后延迟再删一次，覆盖并发读回填的脏数据窗口。

## 检查清单

- [ ] 缓存层级与模式已选定，理由与数据特征匹配
- [ ] 每个缓存项都有 TTL 兜底，热点键 TTL 带随机抖动
- [ ] 穿透/击穿/雪崩三条防线各有对策（含 singleflight 收敛与降级）
- [ ] 一致性方案明确（先更 DB 后删 / 延迟双删），删除失败可重试
- [ ] 命中率、过期、并发回源、故障降级、一致性时序已验证

## 常见病灶

| 病灶 | 风险 | 修正方式 |
|------|------|----------|
| 缓存当真理源 | 脏数据被当权威，一致性崩 | 缓存只作优化，回源以 DB 为准 |
| 忘设 TTL / 键同 TTL | 内存泄漏、旧数据永驻、同时失效引发雪崩 | 强制 TTL 兜底并叠加随机抖动 |
| 更新缓存而非删除 | 并发写覆盖出脏值 | 先更 DB 后删缓存 |
| 双删时序错 | 脏数据窗口没盖住 | 延迟双删，删除失败重试 |

## 输出模板

```text
【层级】本地 / 分布式 / 多级 + 选型理由
【模式】cache-aside / write-through / ...
【失效】TTL(含抖动) + 主动删除 / 版本键
【三防】穿透 / 击穿 / 雪崩 对策；【一致性】先更 DB 后删 / 延迟双删 + 容忍窗口
【验证】命中率 / 过期 / 并发回源 / 降级 / 时序
```
