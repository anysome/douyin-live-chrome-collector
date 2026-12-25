---
name: go-websocket-realtime
description: Go 实时通信模板。覆盖 WebSocket、SSE、连接生命周期、认证、广播、背压、断线重连与事件分发。当用户提到 Go 实时推送、WebSocket、SSE、实时通知、在线状态、广播、长连接、事件推送时路由到此。
license: MIT
user-invocable: false
disable-model-invocation: false
---

# 符箓模板 · Go WebSocket Realtime

## 适用场景

| 场景 | 触发词 | 目标 |
|------|--------|------|
| 单向实时推送 | SSE、实时通知、事件推送、广播 | 以低复杂度建立稳定的 server → client 推送通道 |
| 双向长连接 | WebSocket、在线协作、聊天、presence | 设计连接管理、收发协议、心跳与断线恢复 |
| 事件驱动实时链路 | eventbus、异步事件、订阅、fan-out | 将业务事件安全分发到 realtime 通道 |
| 框架集成 | gin、middleware、auth、路由 | 明确 HTTP 入口、中间件顺序与鉴权接线 |

## darkit 复用路由（决策关键词）

先按场景一句话定位，命中即优先联动对应 darkit skill，避免重复造轮子；完整触发条件与接线核对见 [references/darkit-routing.md](references/darkit-routing.md)：

- **单向推送**（通知、状态流、任务进度、监控）→ `skills/darkit/sse/SKILL.md`；需要 `Last-Event-ID` / 断线重连 / topic broadcast / HMAC auth 时同样走它
- **进程内事件 fan-out**（领域事件、异步任务、多 topic 发布、producer/consumer 解耦）→ `skills/darkit/eventbus/SKILL.md`
- **WebSocket / 统一 HTTP 入口**（项目基于 darkit/gin，复用路由、middleware、auth 接线）→ `skills/darkit/gin/SKILL.md`
- **协议未定 / 非 darkit 生态**（Gorilla、nhooyr、标准库升级，或需先做选型）→ 本 skill 统筹

## 核心原则

```yaml
协议选型: 单向推送优先 SSE；真正双向交互才上 WebSocket；不因“实时”二字默认 WebSocket
连接治理: 明确建连/鉴权/心跳/退出/回收；明确广播/单播/topic broadcast 边界；明确慢客户端与背压
事件解耦: 业务事件优先经 event bus / broker 汇入推送层；handler 不承载复杂领域状态机
可靠性: 断线/重连/重放/幂等/顺序语义讲清；tracing/metrics/日志字段（见 `go-observability`）与连接统计不能后补
```

## Go 版本注意

- **Go 1.22+**：标准库 `net/http` 路径参数增强（`r.PathValue("id")`），简化 WebSocket / SSE 路由
- **Go 1.21+**：SSE 心跳与连接统计用 `log/slog` 替代 `log.Println`（structured: `slog.Int("active", n)`）
- **Go 1.18+**：`iter.Seq` 风格的 SSE 事件流消费（Go 1.23 正式进入标准库；之前可用 channel 替代）

## 协同技能

- `go-http-service`：WebSocket/SSE 入口、middleware、鉴权
- `go-context`：连接生命周期、timeout、cancel
- `go-concurrency`：广播 goroutine、背压、连接池

## 标准 workflow

```text
1. 先判断需求是 SSE 单向推送还是 WebSocket 双向会话
2. 定义连接模型：身份、topic、订阅、广播、背压、关闭语义
3. 判断是否直接复用 darkit/sse 或 darkit/eventbus，避免重复造轮子
4. 若项目基于 darkit/gin，先锁定路由、中间件、auth 接线方式
5. 明确消息协议、重连 / 重放、错误处理、可观测性与压测目标
6. 输出实现骨架、风险清单与验证方案
```

## 示例与参考

典型触发语句、推荐输入、输出骨架与常见误区见 [references/examples.md](references/examples.md)。darkit 生态路由的完整触发条件与分层职责见 [references/darkit-routing.md](references/darkit-routing.md)。

## 设计拆分

### 1. 协议选型先于代码实现

先回答：客户端是否需要真正**双向交互**还是只收推送；是否需要浏览器原生自动重连与 `Last-Event-ID`；是否需要 binary frame / ack / 房间 / presence；连接数、广播频率、单消息大小与延迟目标各是多少。

经验法则：通知中心、任务进度、运营看板、审计流优先 SSE；聊天、协作编辑、双向命令、presence 优先 WebSocket；进程内业务事件 fan-out 优先 eventbus 再桥接。

### 2. 连接生命周期与鉴权

至少定义：建连时机、鉴权方式、topic / room 绑定；心跳 / ping-pong、idle timeout、服务端关闭语义；断线后重连 / 重放 / 补偿 / 降级；多租户、用户隔离、权限边界与广播范围。走 darkit/sse 时由 gin 统管 auth，handler 只承接 realtime 语义。

### 3. 事件分发与背压

关键问题：广播同步还是异步 fan-out；慢客户端如何处理（丢弃 / 限速 / 断开 / 降级）；topic 是否允许 wildcard / 批量订阅；业务事件是否先进 eventbus 再投递。分层职责表见 [references/darkit-routing.md](references/darkit-routing.md)。

### 4. 可观测性与验证

至少覆盖：连接数、活跃 topic、广播速率、失败推送、重连次数、慢客户端数；建连 / auth / 广播失败与写超时、背压触发的日志字段（约束见 `go-observability`）；压测连接建立 / 广播吞吐 / 断线恢复 / 长稳；回归 happy path / unauthorized / disconnect-reconnect / burst broadcast。

## 检查清单

- [ ] 已明确 SSE 与 WebSocket 的协议选型理由
- [ ] 已明确是否优先复用 `darkit/sse`、`darkit/eventbus`、`darkit/gin`
- [ ] 连接鉴权、topic / room、广播边界与关闭语义已定义
- [ ] 背压、慢客户端、重连 / 重放与幂等策略已说明
- [ ] metrics、日志字段（见 `go-observability`）、压测与回归路径已覆盖

## 常见病灶

| 病灶 | 风险 | 修正方式 |
|------|------|----------|
| 需求只是单向推送却硬上 WebSocket | 实现复杂度与运维成本徒增 | 先判断 SSE 是否足够 |
| handler 直接订阅业务事件并拼业务逻辑 | transport 与业务耦合 | 用 service / eventbus 解耦 |
| 无慢客户端策略 | 内存堆积、广播阻塞 | 明确背压、丢弃、断开与限速 |
| 只设计 happy path，不设计断线与重放 | 线上体验碎裂 | 补 reconnect / replay / close 语义 |

## 输出模板

```text
【协议选型】SSE / WebSocket / 混合模式 + 取舍理由
【复用决策】是否联动 darkit/sse、darkit/eventbus、darkit/gin
【连接模型】鉴权、topic/room、广播、关闭、重连
【运行性】背压、可观测性、压测与回归路径
【验证】happy path + auth fail + reconnect + burst broadcast
```
