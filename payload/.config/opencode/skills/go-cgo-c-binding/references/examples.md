# Go CGO C/C++ Binding 示例与参考

## 典型触发语句

- “吾有一个 C++ 库，帮吾用 `extern "C"` 包一层给 Go 调。”
- “这个 C 结构体怎么用 opaque 句柄暴露给 Go？create/destroy 怎么配？”
- “C 侧要回调 Go 函数上报进度，怎么写才不 panic 崩掉？”
- “吾想把一个 Go 对象当 user data 传给 C，回调时再取回来，用什么？”
- “传 Go 的 `[]byte` 给 C 处理会不会被 GC 移走？要不要 `runtime.Pinner`？”
- “跑起来偶发崩溃，说是 cgo argument has Go pointer，怎么排查？”

## 推荐输入信息

开始执行前，最好提供：

- 要封装的 C/C++ 接口清单（头文件或函数签名）
- 是纯 C 还是 C++（C++ 需要额外 `extern "C"` 收口）
- 内存所有权预期：入参谁拷贝、返回值谁释放
- 是否需要 C→Go 回调，回调是否跨 goroutine / 异步
- 是否需要把 Go 对象携带过边界（决定用 cgo.Handle）
- 目标 Go 版本（1.17+ 才有 cgo.Handle，1.21+ 才有 runtime.Pinner）
- 构建方式：静态库 / 动态库 / 直接编译 `.c` `.cpp`（CGO 基础见 `go-cgo-development`）

## 示例输出骨架

```markdown
【C/C++ 导出】
- calc.h: typedef struct Calculator Calculator;  (opaque)
- calc_new / calc_free / calc_add  (extern "C" 包裹)
- calc.cpp: C++ 类藏在实现里，reinterpret_cast 转句柄

【Go 封装】
- type Calculator struct { ptr *C.Calculator }
- New() -> Add() -> Close()  (create/destroy 配对 + finalizer 兜底)

【内存所有权】
- 入参 string: C.CString + defer C.free
- 返回 name: C.GoString 拷回 Go 堆
- C++ 对象: 谁 new 谁 delete（calc_free 内 delete）

【回调】（如需）
- //export goProgress + static gateway 桥接
- gateway 内 defer recover 拦 panic
- user_data 用 cgo.Handle 携带 Go 回调

【对象过界】（如需）
- cgo.NewHandle(obj) -> 传 void* -> Value() 取回 -> Delete()
- 借 buffer: runtime.Pinner.Pin(&data[0]) / defer Unpin()

【验证】
- GODEBUG=cgocheck=1 go test ./...
- 内存路径无泄漏（valgrind / destroy 计数）
- 回调路径 panic 被 recover，不穿 C 栈
```

## 常见误区

- **违反 cgo pointer rules 导致偶发崩溃**：把含 Go 指针字段的 struct、Go slice/map/func 直接传给 C 存储。GC 移动或回收后，C 侧持有的指针悬垂，表现为随机崩溃或 `cgo argument has Go pointer` 报错。改用 `cgo.Handle`（长期持有）或 `runtime.Pinner`（同步借用）。
- **句柄泄漏**：`cgo.NewHandle` 不 `Delete`、C 侧 create 不配 destroy、`C.CString` 忘记 `C.free`。每一处都是持续内存泄漏。规则：NewHandle 配 Delete、create 配 destroy、CString 紧跟 defer free。
- **回调 panic 跨越 C 边界**：`//export` 的 Go 回调里发生 panic，panic 试图 unwind 却撞上 C 栈帧，运行时直接 fatal。gateway 函数必须 `defer recover()` 把 panic 拦在 Go 侧。
- **`extern "C"` 漏了或头文件暴露 C++ 类型**：C++ 函数没包 `extern "C"` 会 name mangling，Go 链接找不到符号；头文件签名里出现 `std::string`、class、模板，Go 无法解析。头文件只留纯 C 接口 + opaque 指针。
- **`//export` 文件里又写 C 函数定义**：同一个含 `//export` 的 Go 文件，其 CGO preamble 里不能再定义（非 static）C 函数，会重复符号。gateway 的 C 实现放到另一个 Go 文件的 preamble，或用 `static` 内联。
- **回调跨 goroutine 访问共享状态不加锁**：C 侧可能在不同线程回调，Go 回调里读写共享 map/slice 会数据竞争。加锁或走 channel，详见 `go-concurrency`。
- **Go 版本不够却用新 API**：`cgo.Handle` 需 Go 1.17+，`runtime.Pinner` 需 Go 1.21+。低版本只能退回手工全局 map + 锁维护 id→对象映射。
