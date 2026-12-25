# Go API Contract 模式细节

SKILL.md 设计拆分的完整代码块与配置项清单下沉于此，需要具体写法时复用。

## 1. 代码优先：swaggo 注释 → OpenAPI

```go
// User 用户资源模型。字段 tag 决定 OpenAPI 属性名与可选性。
type User struct {
	ID    int64  `json:"id"`
	Name  string `json:"name"`
	Email string `json:"email,omitempty"` // omitempty → spec 中为可选属性
}

// GetUser 查询单个用户。
// @Summary      获取用户
// @Description  按 ID 返回用户资源
// @Tags         users
// @Produce      json
// @Param        id   path      int  true  "用户 ID"
// @Success      200  {object}  User
// @Failure      404  {object}  ErrResp
// @Router       /users/{id} [get]
func GetUser(w http.ResponseWriter, r *http.Request) { /* ... */ }
```

```bash
# 安装 CLI 并从注释生成 spec（docs/ 下产出 swagger.json / swagger.yaml / docs.go）
go install github.com/swaggo/swag/cmd/swag@latest
swag init -g cmd/api/main.go -o ./docs --parseDependency --parseInternal
```

- `-g` 指定入口文件（含 general API 注释：`@title`/`@version`/`@BasePath`）
- `--parseDependency` 解析跨包引用的 struct，避免类型缺失
- 产物 `docs.go` 需被 main 匿名 import 才能被 swagger UI 加载

## 2. 契约优先：oapi-codegen spec → Go server/client

`oapi-codegen.yaml`（配置文件，v2 语法）：

```yaml
# 生成 server 侧：接口 + 类型 + chi 路由绑定
package: api
output: internal/api/server.gen.go
generate:
  models: true        # 生成请求/响应 struct
  chi-server: true    # 生成 ServerInterface + 路由注册（也可选 std-http-server）
  strict-server: true # 强类型 handler 签名，编译期约束契约
```

```bash
go install github.com/oapi-codegen/oapi-codegen/v2/cmd/oapi-codegen@latest
# 从 openapi.yaml 生成 Go 代码
oapi-codegen --config oapi-codegen.yaml openapi.yaml
```

生成后实现 `ServerInterface`，契约变则接口签名变，编译即暴露不一致：

```go
// Server 实现由 spec 生成的 ServerInterface。缺方法或签名不符则编译失败。
type Server struct{ /* deps */ }

func (s *Server) GetUser(ctx context.Context, req GetUserRequestObject) (GetUserResponseObject, error) {
	u, err := s.svc.Find(ctx, req.Id)
	if err != nil {
		return GetUser404JSONResponse{Message: "not found"}, nil
	}
	return GetUser200JSONResponse(u), nil
}
```

## 3. Go↔TS 类型共享：tygo

`tygo.yaml`（从 Go struct 单向生成 .ts）：

```yaml
packages:
  - path: "github.com/acme/app/internal/model"
    output_path: "web/src/types/model.ts"
    type_mappings:
      time.Time: "string"   # Go time.Time → TS string（ISO8601）
      uuid.UUID: "string"
```

```go
// Go 侧：omitempty 与指针决定 TS 可选性
type Order struct {
	ID     string  `json:"id"`
	Note   string  `json:"note,omitempty"` // → note?: string
	Amount float64 `json:"amount"`
}
```

```bash
go install github.com/gzuidhof/tygo@latest
tygo generate   # 产出 web/src/types/model.ts，前端直接 import
```

生成结果（前端引用，无手写）：

```typescript
export interface Order {
  id: string;
  note?: string;
  amount: number;
}
```

## 4. 生成前端 client SDK（openapi-typescript）

```bash
# 从 spec 生成前端类型与类型安全 fetch client
npx openapi-typescript openapi.yaml -o web/src/api/schema.d.ts
npm i openapi-fetch
```

```typescript
// 前端调用层：路径、参数、响应类型全部由 schema.d.ts 约束
import createClient from "openapi-fetch";
import type { paths } from "./schema";

const client = createClient<paths>({ baseUrl: "/api" });
// GET /users/{id}：id 与返回类型均来自契约，改契约后此处类型即报错
const { data } = await client.GET("/users/{id}", { params: { path: { id: 1 } } });
```

## 5. CI 校验契约漂移

`Makefile` 目标：

```makefile
# 重新生成所有产物；与提交不一致则 diff 非零，CI 失败
.PHONY: contract-check
contract-check:
	swag init -g cmd/api/main.go -o ./docs --parseDependency
	oapi-codegen --config oapi-codegen.yaml openapi.yaml
	tygo generate
	git diff --exit-code -- docs/ internal/api/ web/src/types/ \
		|| (echo "契约/类型产物已漂移，请重新生成并提交" && exit 1)
```

CI（GitHub Actions 片段）：

```yaml
- name: Contract drift gate
  run: make contract-check   # 生成物与代码不一致即阻断合并
```

## 错误响应契约

统一错误体，spec 与实现共用，避免调用方各猜格式：

```go
// ErrResp 全局错误响应契约。所有 4xx/5xx 走此结构。
type ErrResp struct {
	Code    string `json:"code"`              // 机器可判定的错误码，如 USER_NOT_FOUND
	Message string `json:"message"`           // 人类可读信息
	Details any    `json:"details,omitempty"` // 可选：字段级校验错误等
}
```

| 场景 | HTTP 状态码 | code 约定 |
|------|-------------|-----------|
| 参数错误 | `400` | `INVALID_ARGUMENT` |
| 未认证 | `401` | `UNAUTHENTICATED` |
| 无权限 | `403` | `PERMISSION_DENIED` |
| 资源不存在 | `404` | `NOT_FOUND` |
| 冲突 | `409` | `CONFLICT` |
| 内部错误 | `500` | `INTERNAL` |

## 版本化落地

```text
/api/v1/users   ← 冻结契约，仅接受非破坏演进（加可选字段）
/api/v2/users   ← 破坏性变更（删字段、改类型）落到新版本
```

```yaml
# openapi.yaml 中标记废弃字段，保留过渡期
properties:
  legacyName:
    type: string
    deprecated: true    # 生成的 TS/文档均提示废弃，过渡期后再删
```
