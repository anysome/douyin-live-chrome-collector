---
name: go-web-spa-embed
description: Go + SPA(React/Vue) 全栈集成模板。覆盖 go:embed 打包前端、SPA history fallback、dev/prod 模式切换、API 与静态分离、认证贯通、单二进制部署。当用户提到 Go 全栈、go:embed 前端、Go+React/Vue、SPA 部署、前后端一体、单二进制 Web 时路由到此。
license: MIT
user-invocable: false
disable-model-invocation: false
---

# 符箓模板 · Go Web SPA Embed

## 适用场景

| 场景 | 触发词 | 目标 |
|------|--------|------|
| 单二进制全栈 | Go+React/Vue、单二进制 Web、前后端一体 | 后端与 SPA 打包成一个可执行文件交付 |
| 前端嵌入 | go:embed、embed.FS、静态资源打包 | 用 `//go:embed` 把 dist 编译进二进制 |
| SPA 路由 | history fallback、刷新 404、前端路由 | 非 API 路径统一回退 index.html |
| 双模式开发 | dev/prod、Vite HMR、热更新 | dev 反代 Vite、prod 走 embed |
| 部署交付 | 单文件部署、无 nginx、静态托管 | 免独立静态服务器、开箱即用 |

## 核心原则

```yaml
边界:
  - 集成层只做嵌入、路由分发、模式切换，不重写 HTTP 基础
  - HTTP/middleware/生命周期沿用 go-http-service，本技能不重复
  - API 路由与静态路由分组挂载，前缀清晰不交叉
模式:
  - dev 用 Vite HMR（httputil.ReverseProxy 反代），保留前端热更新
  - prod 用 embed.FS（编译期嵌入），单二进制零外部依赖
  - 模式由 build tag 或环境变量切换，路由装配点唯一
可靠性:
  - SPA history fallback 只对非 /api、非静态资源生效
  - 认证贯通前后端：cookie/JWT 统一，SPA 无 SSR 首屏需显式处理
  - 静态资源按内容 hash 决定缓存策略，index.html 绝不 immutable
```

## Go 版本注意

- `1.16+`：`//go:embed` 指令与 `embed.FS` 可用，`fs.Sub` 取子目录
- `1.22+`：`http.ServeMux` 支持 `方法 + {路径变量}`，API 路由更清爽

## 协同技能

- `go-http-service`：HTTP server、middleware、context、graceful shutdown 基础（本技能建立在其上）
- `go-websocket-realtime`：SPA 需实时推送时的 WebSocket 通道
- `designing-shadcn` / `ui-ux-pro-max`：前端 UI 侧组件与设计

## 标准 workflow

```text
1. 前端构建：npm/pnpm build 产出 dist/（go generate 或 Makefile 触发）
2. embed 嵌入：//go:embed dist + fs.Sub 取子目录为静态文件系统
3. 路由分层：/api 分组 → 静态资源 → SPA history fallback
4. dev/prod 模式：dev 反代 Vite HMR，prod 走 embed，切换点唯一
5. 认证贯通：cookie/JWT 前后端统一，dev 跨端口配 CORS
6. 部署：单二进制交付，静态资源配 gzip/ETag/Cache-Control
```

## 示例与参考

典型触发语句、推荐输入、输出骨架与常见误区见 [references/examples.md](references/examples.md)。embed 嵌入、SPA fallback、Vite 反代、构建触发与缓存头的完整代码见 [references/patterns.md](references/patterns.md)。

## 设计拆分

以下为需逐个拍板的问题，完整写法下沉 patterns.md。

1. **embed 与子目录**：`//go:embed dist` 得到含 `dist` 前缀的 FS，用 `fs.Sub(assets, "dist")` 剥掉前缀，再 `http.FS` 挂载。
2. **SPA history fallback**：非 `/api`、且请求的静态文件不存在时，返回 `index.html`，让前端路由接管；存在则正常返回资源。
3. **dev 反代 vs prod embed**：dev 模式用 `httputil.ReverseProxy` 把非 API 请求转发到 Vite dev server（`localhost:5173`）；prod 模式挂载 embed FS。切换点用 build tag 或 `APP_ENV`。
4. **API/静态分离 + CORS**：API 挂 `/api` 前缀独立分组；dev 前后端跨端口时给 API 配 CORS（`Access-Control-Allow-*`），prod 同源无需 CORS。
5. **认证贯通**：cookie（`HttpOnly`+`SameSite`）或 JWT 前后端统一；SPA 无 SSR，首屏 401 需前端拦截跳登录，不能靠后端重定向。
6. **前端构建对接**：`go:generate` 或 Makefile 触发 `npm/pnpm build`，把 dist 产物落到 embed 指向的目录，构建顺序前端先于 `go build`。
7. **静态资源缓存**：hash 命名的资源（`app.abc123.js`）设 `Cache-Control: immutable`；`index.html` 设 `no-cache`，否则更新不生效。

## 检查清单

- [ ] `//go:embed` 路径与 `fs.Sub` 子目录对齐，构建产物就位
- [ ] SPA fallback 只对非 API、非存在资源生效，API 404 不返回 HTML
- [ ] dev/prod 模式切换点唯一，dev 保留 Vite HMR
- [ ] API 挂独立前缀，dev 跨端口 CORS 已配、prod 同源
- [ ] 认证前后端贯通，SPA 首屏 401 前端可拦截
- [ ] 前端构建先于 go build，产物路径与 embed 一致
- [ ] hash 资源 immutable、index.html no-cache

## 常见病灶

| 病灶 | 风险 | 修正方式 |
|------|------|----------|
| embed 忘了 `fs.Sub` | 资源路径多一层 `dist/` 前缀，全 404 | `fs.Sub(assets, "dist")` 剥前缀 |
| fallback 吃掉 API 404 | API 不存在也返回 index.html，前端拿到 HTML 当 JSON 解析报错 | fallback 前先判 `/api` 前缀，命中则走 API |
| index.html 也缓存 immutable | 前端发版后浏览器仍用旧壳，加载不到新资源 | index.html 设 no-cache，只 hash 资源 immutable |
| dev 未反代 Vite | 改前端要重新 go build，丢掉 HMR | dev 用 ReverseProxy 转发到 Vite |
| SPA 靠后端重定向登录 | 无 SSR 首屏，302 拿不到，白屏 | 后端返 401，前端拦截跳登录 |

## 输出模板

```text
【嵌入】//go:embed 路径 + fs.Sub 子目录
【路由】/api 分组 + 静态挂载 + SPA fallback
【模式】dev 反代 Vite / prod embed 切换点
【认证】cookie/JWT 贯通 + dev CORS
【缓存】hash 资源 immutable + index.html no-cache
【构建】前端 build → embed → go build 顺序
```
