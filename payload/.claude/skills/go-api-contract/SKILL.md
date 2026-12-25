---
name: go-api-contract
description: Go API 契约与全栈类型同步模板。覆盖 OpenAPI/Swagger 生成、Go↔TypeScript 类型共享、契约优先 vs 代码优先、版本化兼容、前端 client SDK 生成。当用户提到 OpenAPI、Swagger、swaggo、oapi-codegen、Go 生成 TS 类型、API 契约、前后端类型同步、tygo 时路由到此。
license: MIT
user-invocable: false
disable-model-invocation: false
---

# 符箓模板 · Go API Contract

## 适用场景

| 场景 | 触发词 | 目标 |
|------|--------|------|
| Go 后端出 OpenAPI | swaggo、OpenAPI、Swagger、spec | 从 Go 服务产出可信 spec |
| 前后端类型同步 | Go 生成 TS、tygo、类型漂移 | Go struct 单向生成 TS 类型 |
| 生成 client SDK | oapi-codegen、client、SDK | 从契约生成前端/Go 调用端 |

## 核心原则

```yaml
事实源:
  - 契约（OpenAPI/proto）是前后端唯一事实源
  - 类型从 Go 单向生成，禁止前端手写与后端对齐
兼容性:
  - 破坏性变更走版本号（v1/v2），字段废弃先 deprecated 再删
一致性:
  - spec 与实现由 CI 校验，禁止契约与代码漂移
```

## Go 版本注意

- 泛型 struct（`type Resp[T any]`）多数生成器无法展开，契约层用具体类型或分开导出
- Go 1.22+ `ServeMux` 的 `方法 + {路径变量}` 可被 swaggo 注释直接描述，无需框架
- `omitempty` 与指针字段影响 TS 可选性（`?`），跨端语义要对齐

## 协同技能

- `go-http-service`：契约落到 handler/service 分层
- `go-grpc-service`：proto 即契约，gRPC 场景以 proto 为事实源
- `go-web-spa-embed`：全栈类型贯通与前端产物内嵌落地

## 标准 workflow

```text
1. 选路线：契约优先（spec 先行）或代码优先（注释生成 spec）
2. 产出 OpenAPI spec（swaggo 注释 或 手写 openapi.yaml）
3. 生成 Go server/client 骨架 + 前端 client SDK / TS 类型
4. 接入 CI 校验：spec 与代码一致、类型产物不漂移
5. 变更走版本与 deprecation 策略，破坏性变更升 major
```

## 示例与参考

典型触发语句、推荐输入、输出骨架与常见误区见 [references/examples.md](references/examples.md)。swaggo 注释、oapi-codegen 配置、tygo 类型生成与 CI 校验脚本见 [references/patterns.md](references/patterns.md)。

## 设计拆分

### 1. 代码优先（swaggo）

Go handler 上写结构化注释，`swag init` 扫描生成 `swagger.json`/`docs.go`。适合已有服务补契约。注释与 `swag init` 命令见 patterns.md。

### 2. 契约优先（oapi-codegen）

先写 `openapi.yaml`，`oapi-codegen` 生成 Go server interface + client + 类型。适合多端协作、契约先定。配置与生成命令见 patterns.md。

### 3. Go↔TS 类型共享（tygo）

`tygo` 从 Go struct 按 build tag/包生成 `.ts` 类型，前端直接引用，杜绝手写漂移。`tygo.yaml` 与 struct 映射见 patterns.md。

### 4. 版本化与兼容

- 破坏性变更（删字段、改类型、改语义）→ 新版本路径 `/v2`；非破坏（加可选字段）→ 同版本内演进
- 废弃字段先标 `deprecated: true`，文档提示迁移，过渡期后删

### 5. 生成前端 client SDK

从 spec 用 `openapi-typescript` / `oapi-codegen` 生成前端调用层，请求/响应类型与后端同源。示例见 patterns.md。

### 6. CI 校验契约漂移

CI 中重新生成 spec 与类型产物，`git diff --exit-code` 校验与提交一致，漂移即失败。脚本见 patterns.md。

## 检查清单

- [ ] 已选定契约优先 / 代码优先并说明理由
- [ ] spec 有单一权威来源（注释生成 或 手写 yaml）
- [ ] 前端 TS 类型由 Go/spec 单向生成，无手写对齐
- [ ] 破坏性变更有版本策略，废弃字段有 deprecation
- [ ] client SDK 与后端类型同源
- [ ] CI 校验 spec 与类型产物不漂移

## 常见病灶

| 病灶 | 风险 | 修正方式 |
|------|------|----------|
| 前端手写 TS 类型对齐后端 | 字段一改就漂移，线上解析错 | tygo/spec 单向生成 |
| 契约当文档、不当事实源 | spec 与实现分裂，误导调用方 | CI 校验一致性 |
| 破坏性变更直接改现有契约 | 老客户端静默崩 | 升版本 + deprecation |
| 泛型 struct 直接进契约 | 生成器展不开、产物残缺 | 契约层用具体类型 |

## 输出模板

```text
【路线】契约优先 / 代码优先 + 理由
【事实源】openapi.yaml 或 swaggo 注释位置
【生成】Go server/client + 前端 TS 类型/SDK 命令
【版本】当前版本 + 破坏性变更策略 + deprecation
【CI】spec 与类型产物漂移校验
```
