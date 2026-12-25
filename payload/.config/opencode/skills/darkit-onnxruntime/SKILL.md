---
name: darkit-onnxruntime
description: >-
  Use this skill whenever writing, reviewing, or debugging Go code that runs ONNX
  model inference via the onnxruntime module (cnb.cool/svn/onnxruntime) — a CGO
  binding to Microsoft ONNX Runtime with generic Tensor[T], fixed and dynamic
  sessions, execution providers (CPU/CUDA/TensorRT/CoreML/DirectML), plus this
  fork's AES-256-GCM encrypted-model loading and machineid-based authorization.
  Trigger on: loading an .onnx model in Go, InitializeEnvironment /
  SetSharedLibraryPath, building input/output Tensors, AdvancedSession or
  DynamicAdvancedSession, running inference, encrypting/decrypting model files,
  per-machine licensed model delivery, or "run an ONNX model from Go". Also use
  when someone mentions onnxruntime_go, ORT, Tensor[float32], EncryptModel,
  AuthorizedSession, or CGO ONNX inference. Emphasize manual Destroy() lifecycle
  and the runtime shared-library requirement — those are the top footguns.
license: MIT
user-invocable: true
disable-model-invocation: false
---

# darkit-onnxruntime

`onnxruntime`（`cnb.cool/svn/onnxruntime`，包名 `onnxruntime_go`）是 Microsoft ONNX Runtime 的
CGO Go 绑定：泛型 `Tensor[T]`、定长/动态两种会话、多种执行后端（CPU/CUDA/TensorRT/CoreML/DirectML），
并在上游基础上加了本 fork 特有的**加密模型加载**（AES-256-GCM）与**基于机器码的授权**。

> 要求 Go 1.24+，CGO 开启。导入：`import ort "cnb.cool/svn/onnxruntime"`。
> 运行期需要 ONNX Runtime 的**动态库**（`.so`/`.dll`/`.dylib`），通过 dlopen 加载——编译不依赖它，
> 但**运行前必须**用 `SetSharedLibraryPath` 指向正确的库文件。

## 生命周期（务必按序，且手动释放）

CGO 对象**不受 Go GC 管理**，每个 Tensor / Session / SessionOptions 都必须显式 `Destroy()`，否则内存泄漏。

```go
ort.SetSharedLibraryPath("/path/to/libonnxruntime.so") // 运行库路径
if err := ort.InitializeEnvironment(); err != nil { /* ... */ }
defer ort.DestroyEnvironment()

// ... 创建 tensor / session，用完各自 Destroy ...
```

## 快速上手（定长会话 AdvancedSession）

输入/输出在创建时绑定，`Run()` 无参、反复复用同一组 tensor：

```go
input, _ := ort.NewTensor(ort.NewShape(1, 3), []float32{1, 2, 3})
defer input.Destroy()
output, _ := ort.NewEmptyTensor[float32](ort.NewShape(1, 2))
defer output.Destroy()

session, err := ort.NewAdvancedSession("model.onnx",
    []string{"input"}, []string{"output"},
    []ort.Value{input}, []ort.Value{output}, nil)
if err != nil { /* ... */ }
defer session.Destroy()

if err := session.Run(); err != nil { /* ... */ }
result := output.GetData() // []float32
```

## 动态会话 DynamicAdvancedSession

每次 `Run` 传入不同的输入/输出，输出可传 nil 让框架自动分配：

```go
session, _ := ort.NewDynamicAdvancedSession("model.onnx",
    []string{"input"}, []string{"output"}, nil)
defer session.Destroy()

input, _ := ort.NewTensor(ort.NewShape(1, 3), []float32{1, 2, 3})
defer input.Destroy()
outputs := []ort.Value{nil}                 // nil => 自动分配
_ = session.Run([]ort.Value{input}, outputs)
out := outputs[0].(*ort.Tensor[float32])
defer out.Destroy()
_ = out.GetData()
```

## Tensor

`Tensor[T]` 是泛型，`T` 受 `TensorData` 约束（float32/float64/int8..int64/uint8../bool 等）。

```go
t, _ := ort.NewTensor(ort.NewShape(2, 2), []float32{1, 2, 3, 4})
_ = t.GetShape()   // ort.Shape ([]int64)
_ = t.GetData()    // []float32，与底层缓冲共享，可原地改写后再 Run
t.ZeroContents()
clone, _ := t.Clone()
_ = clone.Destroy()
_ = t.Destroy()
```

`NewEmptyTensor[T](shape)` 建零值张量作输出；`NewShape(d0, d1, ...)` 构造形状。

## 探查模型输入输出

```go
inputs, outputs, _ := ort.GetInputOutputInfo("model.onnx")
for _, in := range inputs {
    fmt.Println(in.Name, in.Dimensions, in.DataType)
}
```

## 执行后端与选项

```go
opts, _ := ort.NewSessionOptions()
defer opts.Destroy()
// 按平台追加：CUDA / TensorRT / CoreML / DirectML 等（见 references/api.md）
session, _ := ort.NewAdvancedSession("model.onnx", in, out, ins, outs, opts)
```

## 加密模型（本 fork 特有）

用 AES-256-GCM 加密 .onnx，运行时解密到内存直接建会话（明文不落盘）：

```go
key, _ := ort.GenerateEncryptionKey()               // 32B 随机密钥（高熵）
_ = ort.EncryptModel("model.onnx", "model.enc", key) // 发布期加密

// 运行期：从加密文件建会话（内部解密到内存，用后清零明文）
session, _ := ort.NewDynamicAdvancedSessionFromEncryptedFile(
    "model.enc", key, []string{"input"}, []string{"output"}, nil)
defer session.Destroy()
```

**口令加密**：低熵人类口令别直接当密钥，用 PBKDF2 派生：

```go
salt, _ := ort.GenerateEncryptionKey()  // 每模型唯一 salt，随产物保存
key, _ := ort.DeriveKeyFromPassword("my-passphrase", salt, 0) // 0=默认 60 万次迭代
```

## 授权模型（机器码 + 配额）

结合 machineid 授权，把「加密 + 许可」绑到特定机器/模块：

```go
cfg := ort.AuthorizedModelConfig{
    ModuleName:         "face-detect",
    MachineID:          currentMachineID,
    Authorization:      auth,         // 实现 ort.Authorization
    ValidateOnEveryRun: true,         // 每次推理前校验
    QuotaTracker:       ort.NewInMemoryQuotaTracker(),
}
session, err := ort.NewAuthorizedSession("model.enc", cfg,
    []string{"input"}, []string{"output"}, nil)
if err != nil { /* 授权失败/机器不匹配/模块过期 */ }
defer session.Destroy() // 幂等；Destroy 后再 Run 返回 ErrSessionDestroyed

_ = session.Run(inputs, outputs)
```

密钥由 `DeriveModelKey(machineID, moduleName, salt)` 派生——发布期用
`EncryptModelForMachine` 为目标机器加密，运行期用相同三元组重建密钥解密。

## 常见坑（先看）

- **忘记 SetSharedLibraryPath**：`InitializeEnvironment` 报找不到 .so；库文件必须随程序分发。
- **忘记 Destroy**：Tensor/Session/Options 是 C 内存，GC 不回收，会泄漏。
- **形状/类型不匹配**：`NewTensor` 的 `len(data)` 必须等于 shape 各维乘积；T 要与模型算子期望一致。
- **跨会话共享 tensor 的 GetData()**：返回的切片与 C 缓冲共享，Destroy 后不可再用。
- **加密密钥用低熵口令**：请用 `DeriveKeyFromPassword`，勿直接把口令当 key。

## 进一步阅读

- `references/api.md` — 完整会话/张量 API、TensorData 约束、执行后端选项、加密/授权全套函数、
  InputOutputInfo 字段、内存与并发注意事项、常见错误。
