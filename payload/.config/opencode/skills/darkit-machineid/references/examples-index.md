# Examples Index

## 选型速查

| 场景 | 模板 | 说明 |
| --- | --- | --- |
| 默认业务接入 | `../assets/examples/basic_protected_id.go.tmpl` | 用 `ProtectedID()` 与 `GetInfo()` 获取稳定且可观测的标识 |
| 容器实例唯一 | `../assets/examples/container_unique_id.go.tmpl` | 演示 `UniqueIDResult()` 在 `container` / `host` 两种模式下的差异 |
| 扩展绑定来源 | `../assets/examples/custom_binding_provider.go.tmpl` | 演示 `RegisterBindingProvider()` 注册自定义稳定特征 |
| 授权最小闭环 | `../assets/examples/cert_authorizer_flow.go.tmpl` | 演示 builder、签发、验证、提取证书信息 |
| 到期监控 | `../assets/examples/watcher_monitoring.go.tmpl` | 演示 `Watch()`、回调与 watcher 统计 |
| 吊销与版本门禁 | `../assets/examples/revoke_and_validate.go.tmpl` | 演示 `RevokeManager`、动态吊销列表与最低版本限制 |
| 批量签发与验证 | `../assets/examples/batch_issue.go.tmpl` | 演示 `NewBatchIssue()`、`NewBatchValidate()` 与统计函数 |

## 推荐读取顺序

1. 先根据任务类型选模板
2. 再回到 `quickstart.md`、`api-map.md` 或 `cert-workflows.md` 理解语义
3. 需要核对真实实现时，再看 `repo-doc-map.md`

## 常见误区

- 想要稳定绑定却误用 `UniqueIDModeContainer`
- 把 `ProtectedID()` 与 `UniqueID()` 当成同一语义
- 以为 `RevokeManager` 会自动通过公开接口注入到全部 `Authorizer` 工作流
- 直接修改 `.go.tmpl` 却不回头核对 `BindingMode` 与 `Provider` 语义
