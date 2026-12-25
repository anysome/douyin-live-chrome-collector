# Binding And Container

## 默认绑定链

`ProtectedIDResult()` 的默认优先级：

1. `hardware fingerprint`
2. `MAC`
3. `custom provider`
4. `machine_id`

含义：

- **fingerprint**：稳定性最好，优先使用
- **MAC**：作为次优 fallback
- **custom**：业务侧可补充磁盘、云主机元数据等
- **machine_id**：最后兜底

## `ProtectedID` 与 `UniqueID` 的差别

- `ProtectedID`：偏向“稳定绑定”，默认不主动做容器特征派生
- `UniqueID`：偏向“唯一性增强”，容器内会根据配置进入 host / container 策略

## 容器策略

`UniqueIDOptions.Mode`：

- `UniqueIDModeContainer`：更强调实例级唯一性
- `UniqueIDModeHost`：更强调宿主机稳定性

`ContainerBindingConfig.Mode`：

- `auto`
- `host`
- `container`

关键约束：

- `Mode=container` 时，`PreferHostHardware` 不应为 `true`
- `Mode=host` 时，`FallbackToContainer` 不应为 `true`
- `PersistentVolume` 只适合显式 `container` 模式

最佳实践：

- 对 `ProtectedIDWithContainerAware()` / `UniqueIDResult()` 这类显式容器感知 API，优先通过 `ContainerBindingConfig.HintCombineMode` 控制特征合成策略
- `DefaultContainerBindingConfig()` 默认会组合全部稳定容器特征，适合新的 container-aware 接入
- `SetContainerHintCombineMode()` 只建议用于调整底层 `ID()` 在“容器内且拿不到 containerID”时的进程级 fallback
- 需要兼容旧 scoped ID 语义时，显式设置 `HintCombineMode = ContainerHintCombineFirst`，避免误触全局状态

简例：

```go
combineMode := machineid.ContainerHintCombineFirst
cfg := machineid.DefaultContainerBindingConfig()
cfg.Mode = machineid.ContainerBindingContainer
cfg.PreferHostHardware = false
cfg.HintCombineMode = &combineMode

result, err := machineid.ProtectedIDWithContainerAware("your.app.id", cfg)
```

## 自定义绑定提供者

```go
machineid.RegisterBindingProvider("disk", func(appID, machineID string) (string, bool, error) {
    serial := readDiskSerial()
    if serial == "" {
        return "", false, nil
    }
    return serial, true, nil
})
```

设计要点：

- 返回值为空表示当前 provider 不可用
- `stable=false` 会让它失去高优先级意义
- provider 名称要稳定，因为会出现在 `BindingResult.Provider`

对应模板：`../assets/examples/custom_binding_provider.go.tmpl`

## 容器提示扩展

适合在以下场景注册 hint provider：

- Kubernetes Pod / Node 环境变量
- sidecar 注入的元信息
- 编排平台提供的实例标签

## 何时下钻 live code

出现以下情况再回源码：

- 想确认 fallback 顺序是否变化
- 想确认容器策略如何拼装 `ContainerBindingConfig`
- 想确认某平台是否实现了硬件指纹或 MAC 稳定性逻辑
