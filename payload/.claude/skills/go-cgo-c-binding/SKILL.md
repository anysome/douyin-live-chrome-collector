---
name: go-cgo-c-binding
description: Go CGO 封装自写 C/C++ 库模板。覆盖 extern "C"、opaque 句柄接口、内存所有权、cgo pointer rules、C→Go 回调、cgo.Handle、runtime.Pinner、cgocheck。当用户提到封装 C++ 给 Go、extern C、cgo 回调、cgo.Handle、opaque handle、cgo 内存所有权、runtime.Pinner 时路由到此。
license: MIT
user-invocable: false
disable-model-invocation: false
---

# 符箓模板 · Go CGO C/C++ Binding

## 适用场景

| 场景 | 触发词 | 目标 |
|------|--------|------|
| 封装自写 C 库 | extern C、C header、静态库 | 把 C 接口稳妥地暴露成 Go API |
| 包装 C++ 类给 Go | C++ class、name mangling、opaque | 用 `extern "C"` + opaque 句柄跨越 C++ 边界 |
| C 调 Go 回调 | callback、//export、函数指针 | 让 C 侧回调安全穿回 Go，不 panic 越界 |
| 传 Go 对象给 C | cgo.Handle、user data、context | 用整数句柄安全携带 Go 对象过 C 边界 |

## 核心原则

```yaml
边界:
  - 跨 C/Go 边界只传 opaque 句柄（void* 或整数 id），不传 Go 结构体裸指针
  - 谁分配谁释放：C.malloc 的由 C.free，Go 分配的由 Go GC，绝不混手
  - 每个 create 都要有配对的 destroy，句柄生命周期显式管理
可靠性:
  - 不把含 Go 指针的 Go 内存长期交给 C（违反 cgo pointer rules 会崩）
  - C→Go 回调必须经 //export gateway，Go panic 不得跨越 C 栈
  - 长期持有 Go 对象用 cgo.Handle，短期钉内存用 runtime.Pinner
可维护性:
  - C/C++ 侧先用 extern "C" 收口 ABI，再设计 Go 封装层
  - CGO 基础构建（#cgo 指令、链接）见 `go-cgo-development`，本技能不重复
  - 回调并发安全见 `go-concurrency`
```

## 协同技能

- `go-cgo-development`：CGO 基础（`#cgo CFLAGS/LDFLAGS`、构建链接、类型转换），本技能聚焦封装模式不重复
- `go-concurrency`：回调跨 goroutine 的并发安全、锁与 channel 同步
- `go-error-handling`：C 返回码到 Go error 的映射语义

## 标准 workflow

```text
1. C/C++ 侧用 extern "C" 导出稳定 ABI（C++ 消除 name mangling）
2. 设计 opaque 句柄接口：void* handle + create / destroy 配对
3. 约定内存所有权：入参谁拷贝、返回值谁释放、错误路径谁清理
4. （可选）需要 C→Go 回调时，用 //export gateway + 函数指针注册
5. 需要携带 Go 对象过边界用 cgo.Handle；需临时钉 Go 内存用 runtime.Pinner
6. 用 GODEBUG=cgocheck=1 运行验证 pointer rules，跑内存与回调路径
```

## 示例与参考

典型触发语句、推荐输入、输出骨架与常见误区见 [references/examples.md](references/examples.md)。`extern "C"` 包装、opaque handle、`//export` gateway 回调、`cgo.Handle`、`runtime.Pinner` 完整代码与 pointer rules 对照表见 [references/patterns.md](references/patterns.md)。

## 设计拆分

以下每点在 SKILL.md 只留判断要点，完整代码见 patterns.md。

1. **`extern "C"` 包装 C++**：C++ 编译器会做 name mangling，Go 只认 C ABI。用 `extern "C" { ... }` 包住导出函数，把 C++ 对象藏在 `.cpp` 里，头文件只暴露 C 函数与不透明指针。
2. **opaque 指针 / 句柄接口**：头文件用前向声明 `typedef struct Foo Foo;` 或直接 `void*`，配 `Foo* foo_create()` / `void foo_destroy(Foo*)`。Go 侧只持 `*C.Foo`，不碰内部字段。
3. **内存所有权**：明确三条线——入参字符串/字节由 C 侧决定是否拷贝；返回的 C 内存由谁 `C.free`；错误路径上已分配资源谁负责回收。跨边界字符串走 `C.CString` / `C.GoString`，`C.CString` 必须 `defer C.free`。
4. **cgo pointer rules**：**禁止**把含 Go 指针的 Go 内存（如含指针字段的 struct、slice header）传给 C 并让 C 长期存储——GC 移动/回收后即悬垂。传给 C 的必须是 C 内存或不含 Go 指针的数据。
5. **回调 C→Go**：Go 函数加 `//export Name` 导出成 C 可见符号，C 侧通过函数指针调用。gateway 函数负责在 C→Go 边界拦住 panic（Go panic 不能穿过 C 栈）。回调里访问共享状态要加锁（见 `go-concurrency`）。
6. **`cgo.Handle`（Go 1.17+）**：把 Go 对象注册成一个 `uintptr` 句柄传给 C 当 user data，回调时 `handle.Value()` 取回，用完 `handle.Delete()`。这是携带 Go 对象过边界的**唯一安全**方式。
7. **`runtime.Pinner`（Go 1.21+）**：需要短期把 Go 内存指针交给 C（且 C 调用期间不释放）时，用 `pinner.Pin(&obj)` 钉住防 GC 移动，调用结束 `pinner.Unpin()`。
8. **cgocheck**：`GODEBUG=cgocheck=1`（默认开）在运行时检测非法 Go 指针传递；`cgocheck=2` 更严格但慢，用于排查偶发崩溃。

## 检查清单

- [ ] C++ 导出函数已用 `extern "C"` 包裹，头文件无 C++ 专有语法
- [ ] 每个 `create` 都有配对 `destroy`，句柄生命周期清晰
- [ ] 内存所有权三条线（入参/返回/错误路径）已约定，`C.CString` 都 `defer C.free`
- [ ] 没有把含 Go 指针的 Go 内存交给 C 长期持有（符合 pointer rules）
- [ ] C→Go 回调经 gateway，panic 被 recover 拦在 Go 侧
- [ ] 传 Go 对象用 `cgo.Handle`，临时钉内存用 `runtime.Pinner`
- [ ] `GODEBUG=cgocheck=1` 下跑过内存与回调路径，无告警

## 常见病灶

| 病灶 | 风险 | 修正方式 |
|------|------|----------|
| 直接把 Go slice / struct 指针传给 C 存储 | 违反 pointer rules，GC 后悬垂崩溃 | 拷到 C 内存，或用 cgo.Handle / Pinner |
| 直接传 Go 对象指针当 user data | 同上，且 GC 移动后失效 | 换 `cgo.Handle` 整数句柄 |
| 回调里 Go 代码 panic | panic 穿过 C 栈，运行时直接崩 | gateway 内 `defer recover()` 兜住 |
| create 无配对 destroy | 句柄泄漏、C 侧内存泄漏 | 每个 create 配 destroy，Go 侧可挂 finalizer 兜底 |
| `C.CString` 忘记 free | 每次调用泄漏内存 | 紧跟 `defer C.free(unsafe.Pointer(p))` |
| 回调跨 goroutine 访问共享状态无同步 | 数据竞争 | 加锁或走 channel（见 `go-concurrency`） |

## 输出模板

```text
【C/C++ 导出】extern "C" 函数 + opaque 句柄头文件
【Go 封装】create / destroy + 方法集，句柄包成 Go 类型
【内存所有权】入参拷贝方 / 返回释放方 / 错误清理方
【回调】//export gateway + 函数指针注册（如需）
【对象过界】cgo.Handle 携带 / runtime.Pinner 钉内存（如需）
【验证】cgocheck=1 跑内存路径 + 回调路径 + destroy 无泄漏
```
