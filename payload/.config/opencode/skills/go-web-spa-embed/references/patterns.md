# Go Web SPA Embed 模式细节

SKILL.md 设计拆分的完整代码块下沉于此，需要具体写法时复用。HTTP server、middleware、graceful shutdown 等基础沿用 `go-http-service`，本文件只写集成层。

## 1. embed 嵌入与子目录剥离

```go
package web

import (
	"embed"
	"io/fs"
	"net/http"
)

// dist 目录由前端构建产出，编译期整棵嵌入二进制。
// 注意：go:embed 指令必须紧贴变量声明，路径相对本文件所在包。
//
//go:embed all:dist
var distFS embed.FS

// Assets 返回剥掉 dist 前缀后的静态文件系统。
// go:embed dist 得到的 FS 根下带 "dist/" 前缀，
// fs.Sub 取子目录后，根即为前端产物根，路径才对得上。
func Assets() (http.FileSystem, error) {
	sub, err := fs.Sub(distFS, "dist")
	if err != nil {
		return nil, err
	}
	return http.FS(sub), nil
}
```

> `all:dist` 前缀让 embed 连同 `_` 开头的文件（如某些框架的 `_next`）一并嵌入，避免遗漏。

## 2. SPA history fallback handler

```go
// SPAHandler 处理静态资源与前端路由回退。
// 规则：请求的文件存在则直接返回；不存在且非 API 路径，
// 则回退到 index.html，交给前端 router 接管深链接（如 /users/42 刷新）。
func SPAHandler(assets http.FileSystem) http.Handler {
	fileServer := http.FileServer(assets)
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		// API 前缀不在这里处理，避免 fallback 吃掉 API 404。
		// 正常装配时 /api 已由独立 mux 分流，这里是双保险。
		if strings.HasPrefix(r.URL.Path, "/api/") {
			http.NotFound(w, r)
			return
		}

		// 探测目标文件是否存在。
		p := strings.TrimPrefix(path.Clean(r.URL.Path), "/")
		if p == "" {
			p = "index.html"
		}
		if f, err := assets.Open(p); err == nil {
			_ = f.Close()
			setCacheHeaders(w, p) // 见第 6 节
			fileServer.ServeHTTP(w, r)
			return
		}

		// 文件不存在 → 前端路由，回退 index.html（no-cache）。
		w.Header().Set("Cache-Control", "no-cache")
		r.URL.Path = "/"
		fileServer.ServeHTTP(w, r)
	})
}
```

## 3. 路由装配（API 分组 + 静态 fallback）

```go
// NewRouter 组装 API 与静态两套路由。
// API 挂 /api 前缀独立分组，其余路径交给 SPAHandler。
// server、middleware、timeout、shutdown 沿用 go-http-service。
func NewRouter(api http.Handler, assets http.FileSystem) http.Handler {
	mux := http.NewServeMux()

	// API 分组：Go 1.22+ 支持方法 + 路径变量。
	mux.Handle("/api/", http.StripPrefix("/api", api))

	// 静态 + SPA fallback 兜底所有非 API 路径。
	mux.Handle("/", SPAHandler(assets))
	return mux
}
```

## 4. dev/prod 模式切换（build tag）

用 build tag 让 dev 与 prod 各自编译，切换点唯一，prod 不携带反代代码。

```go
// assets_prod.go
//go:build !dev

package web

// StaticHandler 生产模式：挂载 embed 静态资源。
func StaticHandler() (http.Handler, error) {
	assets, err := Assets()
	if err != nil {
		return nil, err
	}
	return SPAHandler(assets), nil
}
```

```go
// assets_dev.go
//go:build dev

package web

import (
	"net/http"
	"net/http/httputil"
	"net/url"
)

// StaticHandler 开发模式：反代到 Vite dev server，保留 HMR。
// 前端跑 `pnpm dev`（默认 5173），非 API 请求透传过去。
func StaticHandler() (http.Handler, error) {
	target, _ := url.Parse("http://localhost:5173")
	return httputil.NewSingleHostReverseProxy(target), nil
}
```

> 运行 dev：`go run -tags dev ./cmd/server`；prod：`go build ./cmd/server`（默认无 dev tag）。
> 也可用 `APP_ENV=dev` 环境变量在单一二进制里分支，代价是 prod 也编入反代代码。

## 5. dev 跨端口 CORS（仅开发）

prod 同源无需 CORS；dev 前端在 5173、后端在 8080 时，给 API 加 CORS middleware。

```go
// devCORS 仅在 dev tag 下装配到 API 链路。
func devCORS(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Access-Control-Allow-Origin", "http://localhost:5173")
		w.Header().Set("Access-Control-Allow-Credentials", "true") // 带 cookie 必需
		w.Header().Set("Access-Control-Allow-Headers", "Content-Type, Authorization")
		w.Header().Set("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
		if r.Method == http.MethodOptions {
			w.WriteHeader(http.StatusNoContent)
			return
		}
		next.ServeHTTP(w, r)
	})
}
```

## 6. 静态资源缓存头

```go
// setCacheHeaders 按文件名决定缓存策略。
// hash 命名的资源（app.abc123.js）内容不变 → immutable 长缓存；
// index.html 是入口壳，每次发版都变 → no-cache，否则更新不生效。
func setCacheHeaders(w http.ResponseWriter, name string) {
	switch {
	case name == "index.html" || strings.HasSuffix(name, "/index.html"):
		w.Header().Set("Cache-Control", "no-cache")
	case hashedAsset.MatchString(name):
		// 构建工具产出的带 hash 文件名，一年 immutable。
		w.Header().Set("Cache-Control", "public, max-age=31536000, immutable")
	default:
		w.Header().Set("Cache-Control", "public, max-age=3600")
	}
}

// 匹配形如 app.4f2a9b.js / chunk-1a2b3c.css 的 hash 文件名。
var hashedAsset = regexp.MustCompile(`\.[0-9a-f]{6,}\.(js|css|woff2?|png|jpg|svg)$`)
```

> gzip/ETag：静态资源可再套一层 gzip middleware；`http.FileServer` 已自动处理 `Last-Modified` 与 `Range`，ETag 可按需补。

## 7. 前端构建触发（go:generate / Makefile）

```go
// gen.go —— go generate ./... 时触发前端构建，产物落到 web/dist。
//go:generate sh -c "cd ../frontend && pnpm install && pnpm build"
package web
```

```makefile
# Makefile —— 保证前端构建先于 go build。
.PHONY: build frontend

frontend:
	cd frontend && pnpm install && pnpm build

# 前端产物必须先就位，embed 才能嵌到最新 dist。
build: frontend
	go build -o bin/server ./cmd/server

dev-frontend:
	cd frontend && pnpm dev        # Vite HMR，端口 5173

dev-backend:
	go run -tags dev ./cmd/server  # 反代到 Vite
```

## 8. 认证贯通要点

- **cookie 方案**：登录后 `Set-Cookie`（`HttpOnly`、`Secure`、`SameSite=Lax`）；dev 跨端口需 `SameSite=None; Secure` + CORS `Allow-Credentials`。
- **JWT 方案**：token 存内存或 `localStorage`，请求带 `Authorization: Bearer`；SPA 刷新后从存储恢复。
- **SPA 首屏**：无 SSR，后端对未认证返回 `401`（JSON），前端拦截跳登录，**不要**用 `302` 重定向——SPA 拿不到跨域 302，会白屏。
