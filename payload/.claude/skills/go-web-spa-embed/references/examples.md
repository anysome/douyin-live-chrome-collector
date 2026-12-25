# Go Web SPA Embed 示例与参考

## 典型触发语句

- “帮吾把这个 React 前端用 go:embed 打进 Go 二进制，单文件部署。”
- “Go 后端 + Vue 的 SPA，刷新子路由就 404，怎么做 history fallback？”
- “想要开发时前端热更新、上线打成单个可执行文件，dev/prod 怎么切？”
- “Go 全栈项目，API 和静态资源怎么分开路由，跨端口 CORS 怎么配？”
- “前后端一体，登录认证怎么在 SPA 和 Go 后端之间贯通？”

## 推荐输入信息

开始执行前，最好提供：

- 前端框架与构建工具：React/Vue + Vite / webpack / Next(SSG 导出)
- 构建产物目录：`dist` / `build` / `out`，以及 embed 相对路径
- 开发模式偏好：Vite HMR 反代，还是纯 embed 重构建
- 认证方式：cookie（`HttpOnly`）还是 JWT（`Bearer`）
- 是否同源部署：prod 是否前后端同端口（决定要不要 CORS）
- 部署形态：单二进制直跑、容器、systemd

## 示例输出骨架

```markdown
【嵌入】
- //go:embed all:dist  → embed.FS
- fs.Sub(distFS, "dist") 剥前缀 → http.FS

【路由】
- /api/*   → API mux（StripPrefix "/api"）
- /*       → SPAHandler（静态 + fallback）

【模式】
- dev:  go run -tags dev，反代 http://localhost:5173（Vite HMR）
- prod: go build，挂载 embed FS

【认证】
- cookie: HttpOnly + SameSite=Lax（dev 跨端口用 None + CORS credentials）
- 首屏 401 → 前端拦截跳登录（不用后端 302）

【缓存】
- app.[hash].js  → Cache-Control: immutable, max-age=31536000
- index.html     → Cache-Control: no-cache

【构建】
- make build: pnpm build（前端） → go build（后端），顺序不可反
```

## 常见误区

- **把 index.html 也设成 immutable**：前端发版后浏览器死抱旧壳，加载不到新 hash 资源，页面像没更新——index.html 必须 `no-cache`。
- **fallback 吃掉 API 的 404**：不存在的 `/api/xxx` 也回退 index.html，前端拿到一坨 HTML 当 JSON 解析直接报错——fallback 前先判 `/api/` 前缀。
- **忘了 `fs.Sub` 剥前缀**：`//go:embed dist` 后直接挂载，所有资源路径多一层 `dist/`，全线 404。
- **dev 不反代 Vite**：改一行前端就得重新 `go build` 再重启，白白丢掉 HMR——dev 模式必须用 `httputil.ReverseProxy` 转发。
- **SPA 靠后端 302 跳登录**：无 SSR 首屏，跨域 302 前端拿不到，只剩白屏——后端返 `401`，跳转交给前端 router。
- **dev 带 cookie 却没配 `Allow-Credentials`**：跨端口 CORS 少了 `Access-Control-Allow-Credentials: true`，cookie 发不出去，一直 401。
- **前端产物没跟上 embed**：`go build` 前忘了先 `pnpm build`，二进制里嵌的是旧 dist——用 Makefile 把 frontend 设为 build 的前置依赖。
