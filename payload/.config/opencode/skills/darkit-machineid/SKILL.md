---
name: darkit-machineid
description: 'Use this skill when working with `github.com/darkit/machineid`: machine identity generation, `ProtectedID`/`UniqueID` selection, container-aware binding, custom binding providers, hardware or MAC fallback logic, and the `cert` authorization workflow for issuing, validating, revoking, watching, or batch-processing client certificates.'
license: MIT
user-invocable: true
disable-model-invocation: false
---

# darkit-machineid

此 skill 为 `github.com/darkit/machineid` 提供 **progressive disclosure** 入口法阵。

目标只有三个：

- 先帮模型快速判断任务属于哪条能力链
- 再只加载最小必要的 `references/` 文档
- 最后如需核对真实实现，再去当前 workspace 搜索 live code

不要把本 skill 当成完整 API 手册；它是 **机器标识与授权体系导航入口**，不是源码镜像。

## 何时触发

当任务涉及以下任一场景时使用：

- 在 Go 服务中接入 `github.com/darkit/machineid`
- 在 `ID()`、`ProtectedID()`、`UniqueID()`、`GetInfo()` 之间做选型
- 处理容器环境、Kubernetes、宿主机 / 容器级绑定差异
- 扩展 `RegisterBindingProvider` 或容器 hint provider
- 排查硬件指纹、MAC 绑定、缓存、跨平台兼容或测试失败
- 使用 `cert` 子包构建授权系统：CA、签发、验证、吊销、监控、批处理
- 为当前仓库编写示例、测试、文档或修复回归问题

## 最小心智模型

先记住 6 层：

1. **Core ID**：`ID()` 提供原始 machine id，`ProtectedID()` 是默认推荐入口
2. **Binding Chain**：默认优先级是 `fingerprint -> MAC -> custom provider -> machine_id`
3. **Unique ID**：`UniqueID()` 在容器场景更强调唯一性，可切 `host` / `container` 策略
4. **Runtime Info**：`GetInfo()`、`GetMACAddress()`、`IsContainer()`、`ClearCache()` 用于观测与排障
5. **Extensibility**：`RegisterBindingProvider()` 与容器 hint provider 用来补充绑定来源
6. **Authorization**：`cert` 子包提供 `AuthorizerBuilder -> CA -> Issue -> Validate -> Extract -> Watch/Revoke/Batch`

如果只需快速上手，先读：

- `./references/quickstart.md`
- `./references/api-map.md`

如果只需直接改模板，优先看：

- `./assets/examples/basic_protected_id.go.tmpl`
- `./assets/examples/container_unique_id.go.tmpl`
- `./assets/examples/cert_authorizer_flow.go.tmpl`

## 推荐工作流

1. 先判断任务属于接入、选型、容器绑定、扩展、授权还是排障
2. 只打开对应的最小 reference，不要一次性加载整套能力
3. 需要确认真实接口或平台差异时，再搜索当前 workspace live code
4. 只有当问题缩到模块级，才继续进入具体源码或 repo 文档

## 任务路由

| 任务类型 | 先读这些内容 |
| --- | --- |
| 选择 `ID` / `ProtectedID` / `UniqueID` | `./references/quickstart.md` + `./references/api-map.md` |
| 容器 / Kubernetes / 绑定策略 | `./references/binding-and-container.md` + `./assets/examples/container_unique_id.go.tmpl` |
| 自定义绑定提供者 / 回退链 | `./references/binding-and-container.md` + `./assets/examples/custom_binding_provider.go.tmpl` |
| 接入 `cert` 授权体系 | `./references/cert-workflows.md` + `./assets/examples/cert_authorizer_flow.go.tmpl` |
| 证书监控 / 到期预警 | `./references/cert-workflows.md` + `./assets/examples/watcher_monitoring.go.tmpl` |
| 吊销列表 / 版本门禁 | `./references/cert-workflows.md` + `./assets/examples/revoke_and_validate.go.tmpl` |
| 批量签发 / 批量验证 | `./references/cert-workflows.md` + `./assets/examples/batch_issue.go.tmpl` |
| 排查机器码变化、日志、测试失败 | `./references/troubleshooting.md` |
| 当前仓库内核对 live code | `./references/repo-doc-map.md` |

## 快速判断规则

- 想要 **不要直接暴露原始机器码**：优先 `ProtectedID()`
- 想要 **容器内实例级唯一性**：优先 `UniqueID()`
- 想要 **拿到绑定模式 / provider / fallback 原因**：用 `ProtectedIDResult()` 或 `UniqueIDResult()`
- 想要 **一次拿到观测信息**：用 `GetInfo()`
- 想要 **做授权签发与校验**：从 `cert.NewAuthorizer()` builder 链开始

## 高价值约束

- `ID()` 返回值视为 confidential，面向外部系统优先传 `ProtectedID()` / `UniqueID()`
- 容器模式要明确区分“宿主机稳定”与“容器实例唯一”，不要混用
- `ProtectedID()` 偏向稳定绑定，`UniqueID()` 偏向唯一性增强，两者语义不同
- 全局缓存会影响同进程观测；做测试或故障复现前可调用 `ClearCache()`
- `cert` 默认有内置 CA 与安全配置；生产环境通常应显式提供 CA 与安全级别
- 吊销管理当前以 `RevokeManager` 独立工作流为主，不要假设它自动暴露在 `Authorizer` 外部接口上

## workspace 搜索提示

当需要核对 live code 时，优先搜索：

- `ProtectedIDResult`
- `UniqueIDResult`
- `RegisterBindingProvider`
- `RegisterContainerHintProvider`
- `DefaultContainerBindingConfig`
- `ProtectedIDWithContainerAware`
- `NewAuthorizer`
- `IssueClientCert`
- `ValidateCert`
- `Watch`
- `NewRevokeManager`
- `NewBatchIssue`
- `NewBatchValidate`

## 使用约束

- 先按任务路由读最小 reference，再决定是否下钻源码
- 引用 API 时优先给出推荐入口，而不是把全部相邻函数都展开
- 处理授权链路时，优先说明“签发 / 校验 / 续期 / 吊销 / 监控 / 批处理”所在阶段
- 若当前 workspace 不是 `github.com/darkit/machineid` 仓库，不要假设 repo-local 文件一定存在

## 模板资源

- `./references/examples-index.md`：按场景选择模板与读取顺序
- `./assets/examples/basic_protected_id.go.tmpl`：默认推荐接入，覆盖 `ProtectedID()` 与 `GetInfo()`
- `./assets/examples/container_unique_id.go.tmpl`：容器唯一性与 `UniqueIDOptions` 示例
- `./assets/examples/custom_binding_provider.go.tmpl`：扩展 `RegisterBindingProvider()` 示例
- `./assets/examples/cert_authorizer_flow.go.tmpl`：`cert` builder、签发、验证的最小闭环
- `./assets/examples/watcher_monitoring.go.tmpl`：证书 watcher、回调与统计信息
- `./assets/examples/revoke_and_validate.go.tmpl`：吊销列表、版本门禁与校验前预检
- `./assets/examples/batch_issue.go.tmpl`：批量签发、批量验证与统计汇总
