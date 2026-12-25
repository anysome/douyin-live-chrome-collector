# Go API Contract 示例与参考

## 典型触发语句

- “帮吾给这个 Go 服务加 Swagger，从 handler 注释生成 OpenAPI。”
- “吾想契约优先，先写 openapi.yaml，再用 oapi-codegen 生成 Go server。”
- “前端老是手写 TS 类型跟后端对不上，怎么从 Go struct 自动生成 TS？”
- “帮吾把前后端类型打通，改一次契约两端都更新。”
- “这个 API 要出 v2，破坏性变更怎么兼容老客户端？”

## 推荐输入信息

开始执行前，最好提供：

- 前端技术栈（React/Vue/纯 TS）与是否需要 client SDK
- 路线偏好：契约优先（spec 先行）还是代码优先（注释生成）
- 现有服务框架（标准库 net/http、gin、chi）
- 是否已有 openapi.yaml 或历史 swagger 产物
- 版本策略：是否已上线、是否有外部客户端依赖
- CI 环境：能否接入 diff 校验门禁

## 示例输出骨架

```markdown
【路线】
- 代码优先：已有服务，swaggo 注释 → swagger.json

【事实源】
- OpenAPI: docs/swagger.yaml（由 swag init 生成）

【生成】
- Go: swag init -g cmd/api/main.go -o ./docs
- 前端: npx openapi-typescript docs/swagger.yaml -o web/src/api/schema.d.ts

【版本】
- 当前 /api/v1，破坏性变更落 /api/v2，废弃字段标 deprecated

【CI】
- make contract-check：重新生成 + git diff --exit-code
```

## 常见误区

- 前端手维护一份 TS 类型跟后端“照着抄”，契约一改就悄悄漂移，线上解析炸
- 把 OpenAPI 当纯文档挂着，实现早就改了，spec 变成误导调用方的假事实源
- 破坏性变更直接改现有契约，不升版本，老客户端静默崩溃
- 泛型响应包装（`Resp[T]`）直接塞进契约，生成器展不开，产物类型残缺
- 只在本地生成一次类型产物，不进 CI，久了没人保证与代码一致
