# darkit 生态路由详解 · Realtime

> SKILL.md 已给出一句话决策关键词。本文件展开每条路由的**触发条件、核对清单与边界**，需要深入时再读。

## 何时直接用 `darkit/sse`

出现以下任一条件，优先联动 `skills/darkit/sse/SKILL.md`：

- 需求本质是 **单向推送**，客户端主要消费通知、状态流、任务进度、监控事件
- 需要 `Last-Event-ID`、断线重连、topic broadcast、HMAC auth 或推送统计
- 项目已经使用 `cnb.cool/zishuo/sse` 或兼容 `darkit/sse` 镜像
- 需要快速搭建一个稳定的 realtime 推送出口，而不是自造 WebSocket hub

接线核对：优先核对 `Hub`、`Serve` / `ServeHandler`、`PushEventHandler`、`WithAuthFunc`、`WithHMACAuth`。

## 何时联动 `darkit/eventbus`

出现以下任一条件，优先联动 `skills/darkit/eventbus/SKILL.md`：

- 实时推送的数据源来自领域事件、异步任务、调度器、消息消费或多 topic 发布
- 需要在进程内解耦 producer / consumer，而不是让 WebSocket / SSE handler 直接持有业务逻辑
- 需要 middleware、filter、topic group、generic pipe 或事件追踪能力

## 何时联动 `darkit/gin`

若项目基于 `darkit/gin`，优先联动 `skills/darkit/gin/SKILL.md`：

- 统一路由入口、middleware 顺序、context、request binding 与错误响应
- 复用 `darkit/gin` 的 auth / middleware 组织方式，避免在 realtime handler 单独造鉴权链
- 让 SSE / WebSocket 入口与现有 HTTP API 共用同一套框架约定

由 gin 负责统一 middleware 与 auth 接线，SSE / WebSocket handler 只承接 realtime 语义。

## 何时使用本通用 Go skill

当项目满足以下情况时，优先由本 skill 统筹：

- 需求尚未确定是 SSE 还是 WebSocket，需要先做协议选型
- 项目不依赖 `darkit` 生态，或存在 Gorilla/WebSocket、nhooyr/websocket、标准库升级路径
- 需要同时讨论连接生命周期、协议语义、广播模型、背压与可靠性边界
- 需要给 AI 一套框架无关的 realtime 架构骨架，再决定是否下钻到 `darkit/sse`

## 分层职责边界

| 层 | 职责 | 禁止 |
|----|------|------|
| transport | WebSocket / SSE 连接管理、编码解码、连接统计 | 混入复杂业务状态机 |
| realtime hub | 广播、topic、订阅、回放、慢客户端治理 | 直接查询深层存储 |
| event layer | eventbus / MQ / scheduler 事件汇聚 | 直接暴露到 client 而不做筛选 |
| service | 权限、数据拼装、业务规则 | 持有底层连接细节 |
