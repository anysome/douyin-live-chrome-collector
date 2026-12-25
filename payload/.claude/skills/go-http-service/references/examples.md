# Go HTTP Service 示例与参考

## 典型触发语句

- “帮吾用标准库 net/http 搭一个 Go API 服务骨架。”
- “这个 Go 服务要补 middleware、request id、recover 和超时控制。”
- “帮吾把 graceful shutdown、配置项和健康检查一起整理出来。”
- “给吾一版 handler / service / storage 分层的 Go HTTP 方案。”

## 推荐输入信息

开始执行前，最好提供：

- 服务目标与接口清单
- 是否只用标准库还是允许第三方 router
- 配置来源：env / file / flag
- 下游依赖：DB、cache、RPC、message queue
- 超时、日志、鉴权、健康检查要求
- 部署环境：容器、K8s、systemd、serverless

## 示例输出骨架

```markdown
【服务结构】
- main: 配置读取、依赖初始化、server 启停
- handler: 请求解析、响应输出
- service: 业务逻辑、超时控制
- store: DB / cache / RPC 封装

【路由】
- GET /healthz
- GET /readyz
- POST /api/orders

【middleware】
- request id
- logging
- recover
- timeout
- auth

【server 配置】
- readHeaderTimeout: 2s
- readTimeout: 5s
- writeTimeout: 10s
- idleTimeout: 60s

【优雅退出】
- signal: SIGINT / SIGTERM
- shutdown timeout: 15s
- cleanup: 停止接流 → 等待请求完成 → 关闭依赖
```

## 常见误区

- 在 `main` 里同时处理配置、路由、业务逻辑，导致文件糊成一团
- 只有 server timeout，没有下游 client timeout
- 忽略 `Shutdown` 返回错误与未完成请求
- middleware 顺序不清，日志、recover、auth 相互打架
