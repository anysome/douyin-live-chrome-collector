# Quick Start

## 先选入口，再写代码

### 1. 默认对外标识

```go
id, err := machineid.ProtectedID("your.app.id")
```

适合：

- 不希望直接暴露原始 `machine id`
- 希望优先使用硬件指纹，失败再回退到 MAC 或 machine id

### 2. 容器内强调唯一性

```go
result, err := machineid.UniqueIDResult("your.app.id", &machineid.UniqueIDOptions{
    Mode: machineid.UniqueIDModeContainer,
})
```

适合：

- Docker / Kubernetes 内区分不同实例
- 需要知道最终 `Mode`、`Provider`、`ContainerMode`、`ContainerID`

### 3. 宿主机稳定优先

```go
result, err := machineid.UniqueIDResult("your.app.id", &machineid.UniqueIDOptions{
    Mode: machineid.UniqueIDModeHost,
})
```

适合：

- 容器重建后仍想尽量绑定宿主机硬件
- 希望显式禁止回落到容器级标识

### 4. 一次拿全量观测信息

```go
info, err := machineid.GetInfo("your.app.id")
```

可直接拿到：

- `MachineID`
- `ProtectedID`
- `MACAddress`
- `IsContainer`
- `ContainerID`

## 接入建议

- 面向服务端数据库或 license 绑定：优先 `ProtectedID()`
- 面向容器实例去重或隔离：优先 `UniqueID()`
- 需要调试 fallback 细节：优先 `ProtectedIDResult()` / `UniqueIDResult()`
- 单测复现缓存问题：调用 `ClearCache()` 后再测

## 对应模板

- 业务接入起手：`../assets/examples/basic_protected_id.go.tmpl`
- 容器唯一性起手：`../assets/examples/container_unique_id.go.tmpl`

## 一眼识别错用

- 直接把 `ID()` 发给外部系统：不推荐
- 需要唯一性却还用 `ProtectedID()`：可能误把 clone 视为同一实例
- 需要稳定宿主机绑定却使用 `UniqueIDModeContainer`：语义错误
