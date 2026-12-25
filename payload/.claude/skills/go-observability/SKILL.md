---
name: go-observability
description: Go 可观测性模板。覆盖 metrics、tracing、logging、OpenTelemetry、pprof、profiling 与性能诊断。当用户提到 Go metrics、tracing、OpenTelemetry、pprof、profiling、性能分析、可观测性时路由到此。
license: MIT
user-invocable: false
disable-model-invocation: false
---

# 符箓模板 · Go Observability

## 适用场景

| 场景 | 触发词 | 目标 |
|------|--------|------|
| 指标采集 | metrics、counter、gauge、histogram | 量化系统行为与性能 |
| 链路追踪 | tracing、span、traceID、OpenTelemetry | 追踪请求跨服务路径 |
| 日志策略 | structured logging、log level、sampling | 平衡可读性与成本 |
| 性能诊断 | pprof、cpu profile、heap profile、goroutine | 定位性能瓶颈与泄漏 |

## 核心原则

```yaml
三大支柱:
  - metrics 可聚合数值(告警趋势)、traces 请求路径(根因)、logs 离散事件(上下文)
采样:
  - 高频指标优先，trace 按 head sampling，错误与慢请求全量记录
成本:
  - 指标基数可控避免高基数维度；日志不与 trace 冗余
诊断:
  - pprof 定位热点与泄漏，生产环境采样，对比 baseline 与异常 profile
```

## Go 版本注意

- **Go 1.22+**：`pprof.Do` + `pprof.Labels` 给采样打业务维度，按 tenant/endpoint 切分火焰图
- **Go 1.21+**：标准库 `log/slog` 取代第三方日志库；`slog.Group` 聚合字段降 handler 开销
- **Go 1.19+**：`runtime.SetMemoryLimit` 配 heap profile 主动控内存基线，避免 OOM 前无征兆

## 协同技能

- `go-http-service`：HTTP metrics、request tracing、handler profiling
- `go-grpc-service`：grpc metrics、distributed tracing
- `go-concurrency`：goroutine 数、阻塞 profile、锁竞争
- `go-context`：traceID/spanID 通过 context 传播

## 标准 workflow

```text
1. 明确观测目标：性能、错误、可用性、业务指标
2. 设计指标体系：RED（Rate/Errors/Duration）+ USE
3. 选型 tracing 策略：入口 span、下游传播、关键点标注
4. 定义日志策略：级别、结构化字段、采样
5. 配置 profiling：pprof 端点、采集频率、保留策略
6. 验证指标、trace、日志、profile 可查询可告警
```

## 示例与参考

- Tracing / Logging(slog) / pprof 三块代码与 yaml 细节见 [references/patterns.md](references/patterns.md)
- 典型触发语句、推荐输入、输出骨架与常见误区见 [references/examples.md](references/examples.md)

## 设计拆分

### 1. 指标设计

| 类型 | 用途 | 示例 |
|------|------|------|
| Counter | 累加事件 | `http_requests_total`, `errors_total` |
| Gauge | 瞬时值 | `active_connections`, `memory_usage` |
| Histogram | 分布 | `request_duration_seconds` |
| Summary | 分位数 | `response_time_p99` |

- **RED**：Rate（请求/错误率）+ Errors（错误计数与类型）+ Duration（P50/P95/P99）
- **USE**：Utilization（使用率）+ Saturation（饱和度）+ Errors（资源错误）

### 2. 三块先问清楚（代码/yaml 见 patterns.md）

- **Tracing（§1）**：span 命名是否描述操作、必填属性(traceID/spanID/parentID)是否齐、传播走 W3C/metadata/context、错误与慢请求是否 100% 采样
- **Logging（§2）**：是否 JSON 结构化、固定字段(time/level/msg/traceID)是否齐、级别是否分明、是否与 trace 冗余
- **Profiling（§3）**：pprof 端点是否隔离认证、采集频率与保留策略、诊断优先级(CPU→Heap→Goroutine→Block/Mutex)

## 检查清单

- [ ] 指标覆盖 RED + USE，高基数维度已控制
- [ ] Tracing 覆盖关键路径与跨服务调用
- [ ] 日志结构化、级别正确、不与 trace 重复
- [ ] pprof 端点已启用并隔离、采集策略已定义
- [ ] 采样策略已定义、错误全量记录、告警规则已配置

## 常见病灶

| 病灶 | 风险 | 修正方式 |
|------|------|----------|
| 指标基数爆炸 | 存储成本爆炸、查询慢 | 控制高基数维度，移除 userID 等 |
| 日志与 trace 重复 | 成本翻倍、混乱 | 日志只带 traceID，详情入 trace |
| 采样策略单一 | 关键问题漏采 | 错误/慢请求 100% 采样 |
| pprof 未隔离 | 生产风险 | 需认证、限流、独立端口 |
| 只采不查 | 存储浪费 | 明确查询与告警用途 |

## 输出模板

```text
【指标】Counter/Gauge/Histogram + RED/USE
【Tracing】span 命名 + 属性 + 传播 + 采样
【日志】结构化 + 级别 + traceID + 采样
【Profiling】pprof 端点 + 采集策略 + 分析工具
【告警】阈值 + 持续时间 + 通知渠道
【验证】指标可查 + trace 可连 + 日志可搜 + profile 可采
```
