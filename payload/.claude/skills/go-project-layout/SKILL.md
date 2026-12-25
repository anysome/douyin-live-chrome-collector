---
name: go-project-layout
description: Go 项目结构模板。覆盖目录结构、cmd/internal/pkg、模块边界、monorepo、多 binary、依赖治理与包职责划分。当用户提到 Go 项目结构、cmd/internal/pkg、monorepo、多 binary、包设计、模块边界时路由到此。
license: MIT
user-invocable: false
disable-model-invocation: false
---

# 符箓模板 · Go Project Layout

## 适用场景

| 场景 | 触发词 | 目标 |
|------|--------|------|
| 新项目起手 | layout、boilerplate、scaffold | 建立可扩展目录结构 |
| 结构治理 | cmd、internal、pkg、module | 划清包边界与依赖方向 |
| 多 binary | monorepo、multi-binary、workspace | 稳定组织多个服务/工具 |
| 依赖收敛 | import cycle、shared lib、common | 控制耦合与复用边界 |

## 核心原则

```yaml
边界:
  - `cmd/` 放入口不放业务，`internal/` 放私有实现，`pkg/` 只放稳定复用库
  - 包名按职责命名，不按技术热词命名
演进:
  - 先小后大，不为未来假想拆过度结构
  - 多 binary 共享代码必须有边界与 owner；monorepo 先定模块关系再定目录
治理:
  - 依赖方向单向，禁止公共包反向依赖业务包
  - shared code 先证明复用价值再抽离
```

## Go 版本注意

- **Go 1.18+**：`go.work`（workspace 模式）原生支持多 module 联调，免外部 `replace`，适合 monorepo + 多 binary
- **Go 1.22+**：`go mod graph -json` 输出机器可读依赖图供 CI 审计；**Go 1.21+**：`toolchain` 指令在 go.mod 指定最低工具链版本

## 协同技能

- `go-http-service` / `go-grpc-service`：服务目录组织
- `go-testing`：测试目录与包结构
- `go-observability`：可观测性组件目录

## 标准 workflow

```text
1. 明确项目是单 binary、多 binary 还是 monorepo
2. 列核心模块、入口点与共享代码边界
3. 设计 cmd/internal/pkg 或子 module 结构
4. 定义依赖方向、公共包抽离条件与禁止项
5. 验证结构是否支撑测试、发布、扩展与协作
```

## 示例与参考

触发语句、推荐输入、输出骨架、常见误区见 [references/examples.md](references/examples.md)；目录职责表、典型骨架、多 binary/monorepo 组织见 [references/patterns.md](references/patterns.md)。

## 设计拆分

### 1. 单 binary 与多 binary

优先区分：

- 单服务：一个 `cmd/<app>` + `internal/`
- 多服务：多个 `cmd/<service>` + 共享 `internal/` 子域或多个 module
- 工具 + 服务混合：CLI 与服务入口分开，不共享脆弱启动逻辑

### 2. `cmd` / `internal` / `pkg`

目录职责表、典型目录骨架见 [references/patterns.md](references/patterns.md)。核心：`cmd/` 只装配不放业务，`internal/` 靠编译器隔离私有实现，`pkg/` 只收真正稳定复用的库（非必需目录）。

### 3. Monorepo 与共享代码

至少明确：

- 共享代码是公共基础库还是临时复用
- 多 module 是否需要 `go work`
- 版本边界在 repo 内还是独立发布
- 如何防止 import cycle 与公共包膨胀

### 4. 依赖治理

重点约束：

- 依赖方向单向，入口依赖实现，实现不反咬入口；shared util 不得偷偷依赖业务状态
- 结构变更要考虑测试目录与发布流水线影响
- 包拆分要服务认知边界，而不是满足目录洁癖

## 检查清单

- [ ] 项目类型：单 binary / 多 binary / monorepo 已明确
- [ ] `cmd` / `internal` / `pkg` 的职责边界已定义
- [ ] 共享代码抽离条件与 owner 已说明
- [ ] 依赖方向、禁止项与 import cycle 风险已检查
- [ ] 结构支持测试、发布、协作与后续扩展，多 module / `go work` 是否需要已判断

## 常见病灶

`cmd` 里堆业务逻辑、`pkg` 成垃圾场、为未来假想拆太多层、shared util 反向依赖业务包等典型病灶与修正方式见 [references/patterns.md](references/patterns.md)。

## 输出模板

```text
【项目类型】single / multi-binary / monorepo
【目录】cmd / internal / pkg / module 划分
【边界】共享代码、owner、依赖方向
【风险】import cycle / pkg 膨胀 / 多 binary 交叉耦合
【验证】build / test / release / 协作路径
```
