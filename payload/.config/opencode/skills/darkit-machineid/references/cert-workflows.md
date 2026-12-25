# Cert Workflows

## 心智模型

`cert` 子包不是单点 API，而是一条授权链：

1. 创建 `AuthorizerBuilder`
2. 配置 CA / 企业标识 / 安全级别 / 缓存
3. 构造 `ClientCertRequest`
4. 签发证书
5. 客户端验证证书
6. 运行中监控到期、失效与吊销
7. 在批量场景中做并发签发与验证

## Builder 起手式

```go
auth, err := cert.NewAuthorizer().
    WithRuntimeVersion("1.2.3").
    WithSecurityLevel(2).
    WithMaxClockSkew(time.Minute).
    Build()
```

高频 builder 能力：

- `WithRuntimeVersion`
- `WithCA`
- `WithEnterpriseID`
- `WithSecurity`
- `EnableAntiDebug`
- `EnableTimeValidation`
- `RequireHardwareBinding`
- `WithCacheTTL` / `WithCacheSize`

## 对应模板

- `../assets/examples/cert_authorizer_flow.go.tmpl`
- `../assets/examples/watcher_monitoring.go.tmpl`
- `../assets/examples/revoke_and_validate.go.tmpl`
- `../assets/examples/batch_issue.go.tmpl`

## 典型工作流

### 1. 生成或加载 CA

- 自带默认 CA 适合 demo / 测试
- 生产环境更推荐显式 `WithCA(cert, key)`
- 需要持久化时调用 `GenerateCA()` + `SaveCA()`

### 2. 构建客户端请求

- 机器身份通常来自 `machineid.ProtectedIDResult()`
- `Identity` 中建议同时填入 `BindingMode` 与 `BindingProvider`
- 业务资料放进 `Company`、`Contact`、`Technical`

### 3. 签发与保存

```go
certificate, err := auth.IssueClientCert(req)
err = auth.SaveClientCert(certificate, "./client-certificates")
```

### 4. 校验证书

`ValidateCert()` 会串起：

- 安全检查（若启用）
- 证书链校验
- 有效期校验
- 版本校验
- 机器码校验

错误判断优先使用：

- `cert.IsSecurityError(err)`
- `cert.IsValidationError(err)`
- `cert.IsConfigError(err)`

### 5. 监控与告警

- `Watch()`：快速启动监控并自动 `Start()`
- `NewCertWatcher()`：高级配置检查间隔、预警期、重试策略
- `WatchEventExpiring` / `WatchEventExpired` / `WatchEventInvalid` / `WatchEventRevoked`：4 类高价值事件

### 6. 吊销列表与版本门禁

- `NewRevokeManager()`：创建独立吊销管理器
- `AddRevocation()` / `RemoveRevocation()`：本地增删吊销项
- `IsRevoked()`：同时判断序列号吊销与最小版本门禁
- `WithRevokeListUpdater()` + `UpdateRevokeList()`：对接远端吊销列表

### 7. 批量签发与验证

- `NewBatchIssue()`：批量签发 builder
- `NewBatchValidate()`：批量验证 builder
- `IssueStats()` / `ValidationStats()`：统计成功率与耗时

## 何时回到源码

- 想确认 builder 默认值
- 想确认安全级别与 anti-debug 行为
- 想确认 `WatchEvent`、batch API、错误码细节
- 想确认吊销管理是否与当前业务流程显式集成
