# onnxruntime_go API 参考

> 与 SKILL.md 配套的详尽参考，按需查阅。

## 目录

1. [环境与运行库](#环境与运行库)
2. [张量 Tensor](#张量-tensor)
3. [会话](#会话)
4. [模型信息](#模型信息)
5. [执行后端与选项](#执行后端与选项)
6. [加密模型](#加密模型)
7. [授权模型](#授权模型)
8. [内存与并发](#内存与并发)
9. [常见错误](#常见错误)

## 环境与运行库

- `SetSharedLibraryPath(path string)`：设置 ONNX Runtime 动态库路径，**必须在 InitializeEnvironment 前调用**。
- `InitializeEnvironment(opts ...EnvironmentOption) error`：初始化全局环境；可传 `WithLogLevelWarning/Error/Verbose` 等。
- `DestroyEnvironment() error`：释放全局环境（程序退出前）。
- `IsInitialized() bool`、`GetVersion() string`。

编译不依赖运行库（通过 dlopen 动态加载），但运行必须能找到 `.so`/`.dll`/`.dylib`。

## 张量 Tensor

`Tensor[T TensorData]`，`TensorData = float32 | float64 | int8..int64 | uint8..uint64 | bool`。

- `NewTensor[T](s Shape, data []T) (*Tensor[T], error)`：`len(data)` 必须等于各维乘积。
- `NewEmptyTensor[T](s Shape) (*Tensor[T], error)`：零值张量（常用作输出）。
- `NewShape(dims ...int64) Shape`（`Shape = []int64`）。
- 方法：`GetData() []T`（与底层缓冲共享）、`GetShape() Shape`、`ZeroContents()`、
  `Clone() (*Tensor[T], error)`、`Destroy() error`、`GetONNXType()`、`DataType()`。

`Value` 是会话输入/输出的统一接口，`*Tensor[T]` 实现之。

## 会话

两种会话，均需 `Destroy()`：

**AdvancedSession**（定长 IO，创建时绑定）：
- `NewAdvancedSession(path string, inputNames, outputNames []string, inputs, outputs []Value, options *SessionOptions) (*AdvancedSession, error)`
- `NewAdvancedSessionWithONNXData(data []byte, ...)`：从内存字节建会话。
- `Run() error`：用绑定的 tensor 反复推理；`Destroy() error`。

**DynamicAdvancedSession**（动态 IO，每次 Run 传入）：
- `NewDynamicAdvancedSession(path, inputNames, outputNames, options) (*DynamicAdvancedSession, error)`
- `NewDynamicAdvancedSessionWithONNXData(data, ...)`
- `Run(inputs, outputs []Value) error`：`outputs` 传 `[]Value{nil}` 时自动分配（返回的 tensor 需自行 Destroy）。
- `RunWithOptions(inputs, outputs, runOptions)`、`Destroy() error`。

## 模型信息

- `GetInputOutputInfo(path string) ([]InputOutputInfo, []InputOutputInfo, error)`
- `GetInputOutputInfoWithONNXData(data []byte)` / `...WithOptions`
- `InputOutputInfo{ Name string; OrtValueType ONNXType; Dimensions Shape; DataType TensorElementDataType }`

## 执行后端与选项

`NewSessionOptions() (*SessionOptions, error)`（用后 `Destroy()`），按平台追加后端：

- `AppendExecutionProviderCUDA(opts)` / `AppendExecutionProviderTensorRT(opts)`
- `AppendExecutionProviderCoreML(flags uint32)`（macOS）
- `AppendExecutionProviderDirectML(deviceID int)`（Windows）
- `AppendExecutionProviderOpenVINO(opts)`
- 线程数、图优化级别等其它 `SessionOptions` 设置项见源码。

不追加任何后端时默认走 CPU。追加的后端需对应版本的运行库支持。

## 加密模型

AES-256-GCM，格式 `magic(8=ORTENC01) + nonce(12) + ciphertext(含 16B tag)`：

- `GenerateEncryptionKey() ([]byte, error)`：32 字节随机高熵密钥。
- `DeriveKeyFromPassword(password string, salt []byte, iterations int) ([]byte, error)`：
  PBKDF2-HMAC-SHA256（`iterations<=0` 用 `DefaultPBKDF2Iterations`=60 万），salt 必填。
- `EncryptModel(in, out string, key)` / `DecryptModel(in, out, key)`（文件级）。
- `EncryptModelData(plaintext, key) ([]byte, error)` / `DecryptModelData(data, key) ([]byte, error)`（内存级）。
- 直接从密文建会话（解密到内存、用后清零明文，不落盘）：
  `NewAdvancedSessionFromEncryptedFile/Data`、`NewDynamicAdvancedSessionFromEncryptedFile/Data`、
  `GetInputOutputInfoFromEncryptedFile`。

密钥派生：`deriveKey` 对高熵密钥做单次 SHA-256；低熵口令务必先 `DeriveKeyFromPassword`。
`DecryptModel` 会把明文模型写盘（0644），注意别把解密产物留在磁盘上，优先用「从密文直接建会话」的接口。

## 授权模型

将加密与机器码许可绑定（配合 machineid/cert）：

- 接口：`Authorization`（`Validate/HasModule/GetModuleQuota/ValidateModule/ExpiresAt/MachineIDs`）、
  `SecurityChecker`（`Check`）、`QuotaTracker`（`Increment/GetCount/Reset`）。
- `InMemoryQuotaTracker`：并发安全的内存配额追踪（`NewInMemoryQuotaTracker()`）。
- `AuthorizedModelConfig{ ModuleName, MachineID, Authorization, SecurityChecker, KeyDerivationSalt, ValidateOnEveryRun, QuotaTracker }`。
- `DeriveModelKey(machineID, moduleName string, salt []byte) []byte`：三元组派生密钥；
  `DeriveModelKeyFromAuth(auth, moduleName, salt)`。
- `NewAuthorizedSession(encPath, cfg, inputNames, outputNames, options)` /
  `NewAuthorizedSessionFromData(encData, cfg, ...)`：建会话时依次做安全检查→授权校验→模块校验→解密。
- `(*AuthorizedSession).Run(inputs, outputs)`：`ValidateOnEveryRun` 时每次推理前复校授权与配额；
  会话销毁后返回 `ErrSessionDestroyed`。`Destroy()` 幂等。
- 发布辅助：`EncryptModelForMachine`、`EncryptModelDataForMachine`、
  `ModelAuthorizationInfo`（含 `ValidateModelHash` 常量时间完整性校验）。

## 内存与并发

- **所有 C 支持的对象（Tensor/Session/SessionOptions/环境）必须显式 Destroy，GC 不回收。**
- `GetData()` 返回的切片与底层 C 缓冲共享；`Destroy` 后不可再访问，`Clone` 可得独立副本。
- ONNX Runtime 的 Session 支持并发 `Run`；`AuthorizedSession` 用 RWMutex，`Run` 并发、`Destroy` 互斥。
- `InitializeEnvironment`/`DestroyEnvironment` 是全局的，非并发安全的初始化点，应在启动/退出单次调用。

## 常见错误

- 找不到运行库 → 检查 `SetSharedLibraryPath` 与库文件是否随程序分发。
- `NewTensor` 数据长度与 shape 不符 → 元素数必须等于各维乘积。
- 解密返回 “decryption failed: invalid key or corrupted data” → 密钥错误或密文被篡改（GCM 认证失败）。
- 授权失败 → 机器码不匹配 / 模块无权限或过期 / 配额超限（`quota exceeded`）。
- `ErrSessionDestroyed` → 会话已 Destroy 后又调用 Run。
