# Go WebSocket Realtime 示例与参考

## 典型触发语句

- “帮吾给 Go 服务设计一套实时通知通道，先判断 SSE 还是 WebSocket。”
- “这个项目是 `darkit/gin`，要补在线状态和事件推送，怎么接最稳？”
- “调度任务完成后要异步通知前端，是否应该先走 `eventbus` 再推送？”
- “我们有聊天 / 协作场景，帮吾把 WebSocket 的连接模型、心跳和广播策略理清。”
- “这个 Go realtime 模块要补断线重连、慢客户端治理和压测检查单。”

## 推荐输入信息

开始执行前，最好提供：

- 实时需求类型：通知流、任务进度、聊天、协作、presence、命令回传
- 客户端类型：浏览器、移动端、桌面端、服务对服务
- 协议约束：是否必须双向、是否需要 binary frame、是否需要自动重连
- 框架与生态：标准库、`darkit/gin`、`darkit/sse`、第三方 WebSocket 库
- 事件来源：HTTP handler、scheduler、MQ consumer、`eventbus`、数据库变更流
- 鉴权与隔离：token、cookie、HMAC、tenant、topic / room 权限
- 运行指标：连接数、广播频率、单消息大小、P95 延迟、容器资源上限

## 复用决策速查

| 现状 | 优先路线 |
|------|----------|
| 只是服务端向浏览器推送通知 / 进度 | 直接用 `darkit/sse` |
| 进程内已有事件流，需要解耦推送链路 | `darkit/eventbus` + `darkit/sse` |
| 项目本身基于 `darkit/gin` | `darkit/gin` + `darkit/sse` / 通用 WebSocket |
| 需要真正双向交互、presence、客户端主动发指令 | 本通用 Go realtime skill，按 WebSocket 设计 |
| 协议未定，需要先做架构选型 | 先用本 skill，再决定是否下钻 `darkit/*` |

## 示例输出骨架

```markdown
【协议选型】
- 当前场景：任务进度 + 通知中心
- 决策：优先 SSE
- 原因：单向推送、浏览器友好、自动重连、实现复杂度低

【复用决策】
- framework: darkit/gin
- realtime transport: darkit/sse
- event fan-out: darkit/eventbus

【连接模型】
- auth: gin middleware 解析用户身份，SSE handler 只接收已认证上下文
- topic: user:{id} + tenant:{id} + job:{id}
- replay: 开启 Last-Event-ID / resend events
- close: 服务关闭时发送 close event，再等待客户端重连

【运行治理】
- metrics: active_connections / push_failures / reconnect_total / slow_clients
- 背压: 单客户端发送队列上限 256；超出时断开并打点
- 压测: 5k 连接、每秒 1000 次广播、断线恢复 30s 观察

【验证】
- happy path: 建连后收到任务进度
- auth fail: 未认证连接返回 401 / 被拒绝
- reconnect: 客户端断线后自动恢复并按 Last-Event-ID 补事件
- burst: 广播突刺下无全局阻塞
```

## 常见误区

- 把“实时”默认等同于 WebSocket，忽略 SSE 已足够覆盖的大量场景
- 直接在 handler 中订阅 MQ / scheduler / DB 事件，导致 transport 与业务强耦合
- 没有 topic / room 权限模型，广播边界模糊，埋下越权风险
- 只测本地少量连接，不测慢客户端、断网重连与 burst broadcast
- 项目已经有 `darkit/sse` 与 `darkit/eventbus`，却又新造一套 hub 与事件总线
