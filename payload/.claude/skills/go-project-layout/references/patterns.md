# Go Project Layout 模式参考

## cmd / internal / pkg 目录职责

| 目录 | 职责 | 禁止 |
|------|------|------|
| `cmd/` | 入口装配、启动参数、依赖注入 | 堆核心业务逻辑 |
| `internal/` | 业务实现、适配器、服务私有包 | 被外部 module 依赖 |
| `pkg/` | 稳定通用库 | 放尚未稳定的共享代码 |

补充约定：

- `internal/` 由 Go 编译器强制包可见性边界，是隐藏实现的首选
- `pkg/` 不是必需目录，没有真正跨项目复用需求时不要预设
- `api/`（proto/OpenAPI）、`configs/`、`deployments/`、`scripts/` 按需补充，不强求

## 典型目录骨架

```text
project/
├── cmd/
│   └── <app>/main.go        # 入口，只做装配
├── internal/
│   ├── <domain>/            # 领域实现，编译器隔离
│   ├── adapter/             # 外部依赖适配器
│   └── platform/            # 内部基础设施封装
├── pkg/                     # 稳定可复用库（可选）
├── api/                     # proto / OpenAPI 契约（可选）
└── go.mod
```

## 多 binary / monorepo 组织

| 形态 | 结构 | 关键约束 |
|------|------|----------|
| 单服务 | 一个 `cmd/<app>` + `internal/` | 结构最小化，不预设分层 |
| 多服务 | 多个 `cmd/<service>` + 共享 `internal/` 子域 | 共享代码有明确 owner |
| 多 module | `go.work` 联调 + 独立 go.mod | 版本边界清晰，防公共包膨胀 |

## 常见病灶

| 病灶 | 风险 | 修正方式 |
|------|------|----------|
| `cmd` 里堆业务逻辑 | 入口膨胀、难复用 | 下沉到 `internal/` |
| `pkg` 成垃圾场 | 耦合扩散 | 只放稳定、真正复用代码 |
| 为未来假想拆太多层 | 结构复杂却空心 | 先按当前边界最小建模 |
| shared util 反向依赖业务包 | import cycle | 重画依赖方向 |
