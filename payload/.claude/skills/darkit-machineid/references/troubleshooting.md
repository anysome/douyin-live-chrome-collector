# Troubleshooting

## 常见症状与排查顺序

### 机器码突然变化

先检查：

1. 是否从 `ProtectedID` 切到了 `UniqueID`
2. 是否进入了容器环境
3. 是否调整了 `UniqueIDOptions.Mode`
4. 是否新增 / 替换了 custom binding provider

### 容器内结果不符合预期

先检查：

1. `IsContainer()` 是否为真
2. `ContainerBindingConfig.Validate()` 是否通过
3. 是否把宿主机稳定需求误配成了 `container` 模式
4. 是否配置了 `PersistentVolume` 但没用显式 `container` 模式
5. 是否误把进程级 `SetContainerHintCombineMode()` 当成高层 API 的首选控制面
6. 对 `ProtectedIDWithContainerAware()` / `UniqueIDResult()`，是否已经显式设置 `ContainerBindingConfig.HintCombineMode`

补充判断：

- 若只有底层 `ID()` 在容器 fallback 时表现异常，优先排查全局 `SetContainerHintCombineMode()`
- 若 `ProtectedIDWithContainerAware()` / `UniqueIDResult()` 结果不符预期，优先排查 `ContainerBindingConfig.HintCombineMode` 与 `Mode` / `PersistentVolume` 的组合

### 测试偶发失败

先检查：

1. 是否受全局缓存影响，必要时调用 `ClearCache()`
2. 是否依赖平台特有实现或运行环境能力
3. 是否 mock 了 provider 但未恢复

### 证书验证失败

先区分：

- `security error`：anti-debug、时间校验、安全策略失败
- `validation error`：过期、机器码不匹配、请求非法
- `config error`：CA、builder、缓存配置不合法

## 高价值测试面

- 绑定链回退是否符合预期
- `host/container` 模式是否输出正确 `ContainerMode`
- 自定义 provider 是否只在内置链失败后接管
- 证书签发后是否能被当前机器验证通过
- 吊销与监控回调是否按预期触发

## 推荐验证命令

在当前仓库内可优先运行：

```bash
go test ./...
go test ./cert/...
go test -run 'TestBinding|TestAuthorizer|TestValidate' ./...
```

