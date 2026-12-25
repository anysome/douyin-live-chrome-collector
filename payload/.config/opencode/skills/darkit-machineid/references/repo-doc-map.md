# Repo Doc Map

仅当当前 workspace 的 `go.mod` 对应 `github.com/darkit/machineid` 时使用本页。

## 先看这些文件

- `README.md`：主包总览、快速开始、`cert` 能力入口
- `cert/README.md`：授权系统完整说明
- `go.mod`：确认模块名与 Go 版本

## 源码分层

- `id.go`：主入口，包含缓存、`ProtectedID`、`UniqueID`、`GetInfo`
- `binding_provider.go`：自定义绑定 provider 注册点
- `container_binding.go`：容器绑定配置与校验
- `container_scope_*.go`：容器环境检测与范围策略
- `hardware*.go`：跨平台硬件指纹实现
- `id_*.go`：各平台 machine id 获取逻辑
- `mac_stability_*.go`：MAC 稳定性判断
- `cmd/machineid/main.go`：基础机器码 CLI 示例
- `cmd/hardware/main.go`：硬件信息 CLI 示例
- `cmd/authorize/main.go`：授权系统完整演示
- `cert/*.go`：授权、吊销、监控、安全检查、batch、工具集

## 搜索建议

优先从这些 symbol 开始：

- `func ProtectedIDResult`
- `func UniqueIDResult`
- `type UniqueIDOptions`
- `type ContainerBindingConfig`
- `func RegisterBindingProvider`
- `func NewAuthorizer`
- `func IssueClientCert`
- `func ValidateCert`
- `func NewCertWatcher`

## 测试入口

- `id_binding_logic_test.go`
- `container_scope_linux_test.go`
- `id_darwin_test.go`
- `id_linux_internal_test.go`
- `cert/*_test.go`

