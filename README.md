# 抖音直播采集器（独立组件仓）

`asfun/dsh-fun-live` 的 `douyin-collector` 独立组件。把自己起一个 Chrome、
用 CDP 截直播间 WebSocket 帧（`mode=ws`，默认）或轮询聊天区 DOM（`mode=danmaku`，备选），
翻译成**规范事件**批量 `POST /funlive/home/events` 写进家。

- 不 import 家或舞台，不读 `config.json`，不依赖家的 `backend/package.json`。
- 唯一握手点：`--home=<homeUrl>`；`--roomId` / `--mode` / `--session` / `--profile` 全部命令行注入。
- 事件契约见 `docs/COLLECTOR-DOUYIN.md`；家侧接口事实源见 `asfun/dsh-fun-live` 的
  `docs/COMPONENT-INTEGRATION.md` 与 `docs/HOME-API.md`。

## 安装（解压即用，不执行 npm install）

从本仓 [Release 附件](https://cnb.cool/asfun/douyin-live-chrome-collector/-/releases/download/v0.3.0/douyin-live-chrome-collector.tar.gz)
下载 `douyin-live-chrome-collector.tar.gz`，解压到 `asfun/dsh-fun-live` 的
**`backend/collectors/`**（组件包自带 `manifest.json`，由家的 `components.scan()` 按 `id` 发现；解压到 `DATA_ROOT` 下家看不见）：

```
curl -fLO https://cnb.cool/asfun/douyin-live-chrome-collector/-/releases/download/v0.3.0/douyin-live-chrome-collector.tar.gz
tar -xzf douyin-live-chrome-collector.tar.gz -C <dsh-fun-live>/backend/collectors/
```

包内是 esbuild 构建后的精简产物（`combine.mjs` / `collector.mjs` / `danmaku.mjs`），已内联
`events.mjs` / `poster.mjs` / `protobufjs` 与 `douyin.proto.json`，**不要再 `npm install`**，
也不需要 `node_modules/` 或 proto JSON 文件。
不要与旧副本同时存在：两个 `manifest.json` 都是 `id=douyin-live-chrome-collector` 时 `scan()` 会静默跳过一个。
登录态与代码目录分离：家注入 `--profile={dataDir}/browser`，落 `DATA_ROOT/douyin-live-chrome-collector/browser`，
升级组件包不丢 cookie。

## 手动启动

需要本机 Chrome / Edge / Chromium（无则 `CHROME_BIN=/path/to/chrome` 指定），不执行 `npm install`：

```
node combine.mjs \
  --mode=ws \
  --roomId=460957224524 \
  --home=http://127.0.0.1:7390 \
  --session=20261216-001 \
  --profile=<组件包>/browser
```

任意 cwd 启动都成立：不传 `--profile` 时默认落组件包内 `browser/`（基于 `import.meta.url`，
不随 `process.cwd()` 漂），绝不出现 `storages/`。首次运行会弹出 Chrome 让你登录抖音
（礼物消息需要登录；无头模式抖音不推完整数据，窗口请保持可见但可移到屏幕外）。

| 参数 | 说明 |
|---|---|
| `--mode` | `ws`（默认，CDP 截 WebSocket）/ `danmaku`（DOM 轮询，备选）；优先级 `--mode=` > `manifest.config.mode` > `ws` |
| `--roomId` | 直播间号（`live.douyin.com/` 后面那串数字） |
| `--home` | 家的控制端口地址（默认 `http://127.0.0.1:7390`） |
| `--session` | 场次 id；家启动时按当前 live 场次显式注入；无 live 场次时该项被丢掉 |
| `--profile` | 登录态目录；家注入 `{dataDir}/browser`，手动启动默认组件包内 `browser/` |
| `--batch` / `--flush-ms` | 批量上报条数与最长攒批窗口（默认 20 条 / 100ms） |
| `--cdp-port` | 浏览器调试端口（默认 `ws` 9227 / `danmaku` 9226） |

一般不用手动跑：控制台「直播配置」填 roomId → 「服务组件」页启 `douyin-live-chrome-collector`，
家按 manifest 的 `cmd` 模板渲染出启动命令。

## 自测与发包

```
npm ci
npm test                 # 离线自测：events / poster / manifest 契约 / 发布包产物
sh scripts/pack-release.sh   # 产出 dist/douyin-live-chrome-collector.tar.gz（精简构建产物）
```

CI（`.cnb.yml`）在 push / PR 上跑 `npm ci && npm test`，并构建发布归档、
离线校验解压后仅含运行必需的精简产物与 `manifest.json`（无文档 / 测试 / 源码 / `node_modules`）、任意 cwd 可启动；推送 Tag 时自动跑测试、
打包并把发布包上传到对应 Release 附件（需先有该 Tag 的 Release）。真机回归（Chrome 登录态 +
直播间 5 类事件 + 风控停写 + 默认/显式 `--profile` 落盘）容器无环境，需在本地按本节执行。
