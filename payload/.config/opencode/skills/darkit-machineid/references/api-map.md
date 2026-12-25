# API Map

## 主包高频 API

| API | 用途 | 何时优先使用 |
| --- | --- | --- |
| `ID()` | 读取原始 machine id | 只在内部计算或调试时 |
| `ProtectedID(appID)` | 返回推荐的受保护标识 | 默认业务接入首选 |
| `ProtectedIDResult(appID)` | 返回绑定模式与回退细节 | 需要观测绑定链时 |
| `UniqueID(appID)` | 返回唯一性增强标识 | 容器与实例隔离 |
| `UniqueIDResult(appID, opts)` | 返回唯一性增强结果详情 | 需要控制 `host/container` 策略 |
| `ProtectedIDWithMAC(appID)` | 强制走 MAC 绑定 | 有明确 MAC 绑定诉求时 |
| `GetMACAddress()` | 获取主 MAC | 调试硬件绑定 |
| `GetInfo(appID)` | 聚合系统信息 | 快速诊断与展示 |
| `IsContainer()` | 判断容器环境 | 决定绑定策略 |
| `ClearCache()` | 清空缓存 | 测试、排障、热切换 |

## 扩展 API

| API | 用途 |
| --- | --- |
| `RegisterBindingProvider(name, fn)` | 注入额外绑定来源，例如磁盘序列号、云元数据 |
| `RegisterContainerHintProvider(fn)` | 注入容器提示信息，辅助容器级派生 |
| `DefaultUniqueIDOptions()` | 获取默认唯一性配置 |
| `DefaultContainerBindingConfig()` | 获取默认容器绑定配置 |

## `cert` 子包高频 API

| API | 用途 |
| --- | --- |
| `cert.NewAuthorizer()` | 授权系统 builder 入口 |
| `Build()` | 构建 `Authorizer` |
| `GenerateCA()` / `SaveCA()` | 生成并持久化 CA |
| `IssueClientCert()` | 签发客户端证书 |
| `ValidateCert()` | 校验证书、版本、机器码与安全状态 |
| `ExtractClientInfo()` | 从证书提取客户信息 |
| `Watch()` / `NewCertWatcher()` | 启动证书到期 / 吊销监控 |
| `Revoke()` / `IsRevoked()` | 证书吊销与查询 |
| `NewClientRequest()` | 构造证书请求 |

## 决策口诀

- **稳定优先**：`ProtectedID`
- **唯一优先**：`UniqueID`
- **可观测优先**：`*Result` / `GetInfo`
- **授权优先**：`cert.NewAuthorizer()`

