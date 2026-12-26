# 抖音采集器 · 迁移口径与事件契约

本仓是 `asfun/dsh-fun-live` 的 `douyin-collector` 独立组件仓。接口事实源是
`asfun/dsh-fun-live` 的 `docs/COMPONENT-INTEGRATION.md` 与 `docs/HOME-API.md`；
本文只记本组件自己的事件映射、上报与风控口径（从家仓 `docs/COLLECTOR-DOUYIN.md` 迁移）。
家侧 0.3.0 起自家接口统一 `/funlive/` 前缀：事件写入口 `POST /funlive/home/events`，
旧 `/home/events`、`/api/ingest` 一律 404（无兼容别名）；`--home=<homeUrl>` 仍指向 7390 控制端口。

## 唯一握手点与交付契约

- 家渲染 `manifest.json` 的 `cmd`，只通过 `--home=<homeUrl>` 注入家控制端口；
  `--roomId` / `--mode` / `--session` / `--profile` 全部命令行注入。
- `manifest.json` 的 `id` 保持 `douyin-live-chrome-collector`、`kind` 保持 `collector`，
  `cmd` 保持 `--profile={dataDir}/browser`（`{dataDir}` = `DATA_ROOT/douyin-live-chrome-collector/`）。
- 发布包下载解压到 `backend/collectors/douyin-live-chrome-collector/` 即被家的 `components.scan()` 按 `id` 发现；
  登录态落 `DATA_ROOT/douyin-live-chrome-collector/browser`，与代码目录分离，升级组件包不丢 cookie。
- 本期不改造装载边界，解压到 `DATA_ROOT` 下当前家看不见；且不要与旧副本同时存在
  （同 id 会被 `scan()` 静默去重跳过一个）。

## 事件映射

| 抖音原生 | 规范 `kind` | 备注 |
|---|---|---|
| `WebcastChatMessage` | `chat` | `content` → `text` |
| `WebcastGiftMessage` | `gift` | `gift.name` + `count`（`comboCount`/`repeatCount`）+ `valueYuan`（`diamondCount/10`） |
| `WebcastMemberMessage` | `enter` | `text: "来了"` |
| `WebcastLikeMessage` | `like` | `text: "点赞"` |
| `WebcastSocialMessage` | `follow` | `text: "关注了"` |
| 风控 / 掉线 | `system` | `text: "source.offline"` |

**平台私有字段不出采集器**：`diamondCount`、`comboCount`、`nickName`、`content`
在 `events.mjs` 里就翻译成规范字段（`gift.valueYuan` / `gift.count` / `user.name` / `text`）。
`danmaku.mjs`（DOM 轮询）只有昵称没有 uid，`user.uid` 留空、`name` 是昵称。

### 保留的两件非聚合处理

- **连击只转发 `repeatEnd` 那条**：一波连击发 `repeatEnd=0` / `repeatEnd=1` 两条，
  只转发结束那条（此时 `comboCount` 是最终连击数）；无 `repeatEnd` 的单发礼物照常转发。
- **按 `id` 去重**：平台重发 / 断线补读造成的真重复，采集器用有界窗口（20k 条）挡一次，家再兜底。

除此之外**不做任何取舍**：不合并、不按窗口聚合、不按 uid 归并 —— 那是家的读侧
（`GET /funlive/home/events?collapse=...` / `POST /funlive/home/aggregate`）的事。

## 写出去的形状

```
POST /funlive/home/events
{ "session": "20261216-001",                 // --session 有值才带；没有就缺省，家按当前场次补
  "events": [ { "id": "douyin:7382…",
                "kind": "chat",
                "platform": "douyin",
                "ts": 1742000000123,
                "user": { "uid": "123", "name": "小王", "masked": false,
                          "guardLevel": 0, "isAdmin": false },
                "text": "你好" } ] }
```

- **`id`**（稳定）：平台 `Common.msgId` 优先 → `douyin:<msgId>`；
  没有就用合成 id `douyin:<room>:<uid>:<ts>:<指纹12位>`（没 uid 时 uid 段是 `anon`）
  （指纹 = `kind|uid|text|礼物名:数量` 的 sha1 前 12 位，不含 ts）——
  **同一条消息重连补读算出同一个值**，家按它幂等。DOM 轮询那条路用 `dom-<data-id>@<ts>` 当 msg_id。
- **必填三件套 `id / kind / ts` 一定带上**；`user` 缺失按匿名观众（`name: "观众"`）。
- `gift` 只在 `gift` 出现；`amount` 抖音这条链路不产出。
- **`session` 由控制面显式注入**：关舞台收场后继续写旧分片，直到被停；没有 live 场次时落 `_default`。
- **只走 `/funlive/home/events` 一条写入路径**：旧 `/api/ingest`（0.3.0 起为 `/funlive/api/ingest`）已下线，写入失败按「失败重试」处理。

## 批量与重试

- 攒够 **20 条** 或等 **100ms** 发一次 `POST /funlive/home/events`（`--batch` / `--flush-ms`）。
- **失败整批放回缓冲**（保序、不丢），退避 **2s 起**：`1000 * 2^failed` → 2/4/8/15/15…（15s 封顶）。
- **重试不产生重复事件**：靠 `event.id`，家侧重复计入 `dups`（不算 `rejected`）。
- 整批保序靠两处数组顺序：`stopWrite`/`flush` 回填 `retry` 到队头、`flush()` 开头
  `this.buf = this.retry.concat(this.buf)`（retry 在 buf 前），逐批 `await post`，一批失败 `break`。
  家的 `seq` 写入时才分配，所以「采集器送出的顺序 == 家侧 `seq` 的顺序」。用例见 `tests/test_poster.mjs` ⑤。
- 退出（`SIGINT`/`SIGTERM`）：`poster.close()` 再试几轮把攒着的吐出去，然后打一行 `status=` 日志。
- ⚠️ 退避定时器是 `unref()` 掉的，不会把 Node 进程吊住等它到点；`close()` 会直接拉一轮 `flush()`，
  退出时攒着 / 等重传的那批照样发出去，不丢数据。

## 风控停写（-352 / -412 / 验证码）

- 信号来源：帧的 `method` / `payload` 文本、`Network.responseReceived` 的 412/403、
  DOM 轮询读到的聊天区文本；判据是 `events.mjs` 的 `isRiskSignal()`。
- 命中后：**停写**（`poster.stopWrite()` 丢掉 `buf + retry` 的未落地平台事件，在途那批不算）；
  **写一条 `system` 事件**（`text: "source.offline"`，`user.name: "system"`）并立刻 `kick()`
  让它落地；控制台（`/funlive/api/procs/logs`）能看到 `status={...}` 那行。
- **停写不退出进程**：采集器还在，只是不再往家写平台事件。家不管平台规则 —— 停不停是采集器自己说了算。
- 三处实现合起来才成立：`stopWrite()` 清 `buf` + 清 `retry` + 取消定时器；
  `flush()` 开头 `if (this.stopped && !isSystemBatch) return`（`isSystemBatch` 隐含
  `this.retry.length === 0` 前置，改 `stopWrite()` 必须连带复核）；
  `kick()` 停写后只发 system 那一条。`collector.mjs` 与 `danmaku.mjs` 的 `onRiskSignal()`
  是同一份代码的两份拷贝，**两处都改**。用例见 `tests/test_poster.mjs` ③b。

## 自测

```
npm ci && npm test
```

`tests/test_events.mjs`（规范化 + id + 风控信号 + 去重窗口）、
`tests/test_poster.mjs`（批量 / 重试不重复 / 风控停写 / 家不在）、
`tests/test_contract.mjs`（manifest 契约 + `--profile` 默认路径 + 依赖随包）。
全部不依赖 Chrome / 家服务 / 直播网络。
