# Go WebSocket Realtime Skill

## 模块名称与定位

`go-websocket-realtime` 是面向 Go 项目实时通信开发的高频 skill，用于统一处理 SSE / WebSocket 选型、连接生命周期、事件分发、鉴权、背压与运行治理。

## 存在理由

Go 项目中的“实时需求”极易被误判：很多场景本质是单向推送，却被直接做成高成本 WebSocket；另一些场景则需要真正双向交互，却只补了半套连接管理。该 skill 用统一骨架帮助 AI 先做协议与复用决策，再落到实现与 review。

## 核心职责

- 判断该直接复用 `darkit/sse`，还是进入通用 WebSocket 方案
- 指导 `darkit/eventbus` 与 realtime transport 的协同接线
- 约束连接鉴权、topic / room、广播、背压、重连与关闭语义
- 帮助输出可直接进入实现、评审或压测的 realtime 方案

## 非目标

- 不替代具体 WebSocket 库 API 文档
- 不直接实现完整聊天协议或协作协议
- 不覆盖跨进程消息总线、MQ 或 IM 系统的全部细节

## 依赖关系

- 核心入口：`SKILL.md`
- 示例与输出骨架：`references/examples.md`
- 强复用 skill：`skills/darkit/sse/SKILL.md`、`skills/darkit/eventbus/SKILL.md`
- 框架协同：`skills/darkit/gin/SKILL.md`
- 邻近通用 skill：`go-http-service`、`go-observability`、`go-testing`

## 快速使用

1. 打开 `SKILL.md`，先判断协议选型与复用路线。
2. 若需求是单向推送，优先下钻 `darkit/sse`；若事件源复杂，再联动 `darkit/eventbus`。
3. 若项目基于 `darkit/gin`，统一由 gin 负责路由、middleware 与 auth 接线。
4. 若需求是双向交互或协议未定，再按本 skill 输出通用 Go realtime 架构骨架。
