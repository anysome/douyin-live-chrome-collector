---
name: go-cgo-development
description: Go CGO 开发模板。覆盖 #cgo 指令、C↔Go 类型映射、字符串/字节转换、内存管理、pkg-config、静态/动态链接、调用现成 C 库(sqlite/ffmpeg/opencv)。当用户提到 CGO、cgo、import "C"、调用 C 库、#cgo、C 绑定、pkg-config、C.CString 时路由到此。
license: MIT
user-invocable: false
disable-model-invocation: false
---

# 符箓模板 · Go CGO Development

CGO 总纲：Go 调用现成 C 库。自写 C/C++ 封装走 `go-cgo-c-binding`，跨平台构建走 `go-cgo-cross-build`。

## 适用场景

| 场景 | 触发词 | 目标 |
|------|--------|------|
| 调用现成 C 库 | sqlite、ffmpeg、opencv、libssl | 用成熟 C 库的能力，不重复造轮子 |
| CGO 基础 | import "C"、#cgo、C.CString | 打通 Go↔C 边界，类型与内存正确 |
| 性能库集成 | SIMD、编解码、加解密 | 复用高性能 C 实现，避免纯 Go 重写 |

## 核心原则

```yaml
前提:
  - CGO_ENABLED=1 且本机有 C 工具链(gcc/clang)，否则编译失败
  - 依赖的 C 库头文件与链接库必须可被找到(CFLAGS/LDFLAGS/pkg-config)
边界:
  - 跨语言调用有栈切换开销，边界要最小化：批量进出，别在热路径逐次跨界
  - C 侧分配的内存 Go GC 不管，必须显式 C.free 释放
  - 不要把 Go 指针交给 C 长期持有(违反 cgo pointer 规则，1.17+ 用 cgo.Handle)
错误:
  - C 函数错误从返回码或 errno 取，不能靠 panic
  - C.CString / C.CBytes 一旦成功，defer 释放紧跟其后
```

## Go 版本注意

- CGO 需本机 C 工具链，交叉编译要配 `CC`/`CXX`（详见 `go-cgo-cross-build`）
- Go 1.17+ 提供 `runtime/cgo.Handle`：安全地把 Go 对象经 C 往返，替代裸指针 hack
- 每次 Go→C 调用都有栈切换与调度成本，微秒级但热路径累积明显

## 协同技能

- `go-cgo-c-binding`：封装自写 C/C++、头文件组织、`extern "C"`、回调
- `go-cgo-cross-build`：跨平台构建、`CC` 交叉工具链、musl/静态发布
- `go-error-handling`：errno/返回码到 Go error 的语义映射与包装

## 标准 workflow

```text
1. 定位目标 C 库：头文件、链接库、pkg-config 名(如 sqlite3、libavcodec)
2. #cgo 配置 CFLAGS(-I 头文件路径) 与 LDFLAGS(-l 库名 / pkg-config)
3. import "C" 之上写 preamble 注释：#include 头文件，紧贴 import "C"
4. C↔Go 类型映射：C.int/C.char/C.double/C.size_t/unsafe.Pointer
5. 内存管理：C.CString → defer C.free，C.CBytes 同理，谁分配谁释放
6. 错误处理：检查 C 返回码，必要时取 errno，映射成 Go error
7. 链接验证：CGO_ENABLED=1 go build，跑通再确认静态/动态链接方式
```

## 示例与参考

典型触发语句、推荐输入、输出骨架与常见误区见 [references/examples.md](references/examples.md)。类型映射表、`#cgo pkg-config` 示例、`C.CString`/`defer C.free` 模式、sqlite3 完整小例、静态 vs 动态链接对照见 [references/patterns.md](references/patterns.md)。

## 设计拆分

具体写法下沉 patterns.md，此处只列决策点：

1. **`import "C"` 与 preamble** — preamble 紧贴 `import "C"`（中间无空行）写 `#include`/C 声明；`import "C"` 是伪包，独立成句不与他项合并。
2. **`#cgo` 与 pkg-config** — `CFLAGS: -I` 头文件、`LDFLAGS: -L -l` 库；优先 `#cgo pkg-config: sqlite3` 自动填充；可加平台约束 `#cgo linux ...`。
3. **C↔Go 类型映射** — `C.int`/`C.double`/`C.size_t`/`unsafe.Pointer` 跨界需显式转换，对照全表见 patterns.md。
4. **字符串转换** — `C.CString`（堆分配，`defer C.free(unsafe.Pointer(...))` 紧跟）、`C.GoString`/`C.GoStringN`（按长度不截断 `\0`）。
5. **字节与数组** — `C.CBytes`（需 free）、`C.GoBytes`（拷贝）、slice 传址 `(*C.char)(unsafe.Pointer(&b[0]))` 仅调用期有效。
6. **静态 vs 动态链接** — 动态默认（依赖目标机 `.so`/`.dylib`）、静态自包含（体积大、注意许可证），对照见 patterns.md。
7. **错误处理** — 查返回码/errno，封装成 `func() error`，别让 C 错误裸奔到调用方。

## 检查清单

- [ ] CGO_ENABLED=1，本机/CI 有对应 C 工具链
- [ ] 头文件与链接库路径已配（CFLAGS/LDFLAGS 或 pkg-config）
- [ ] preamble 紧贴 import "C"，无空行，import 未与他项合并
- [ ] 每个 C.CString/C.CBytes 都有对应 defer C.free
- [ ] 未把 Go 指针交给 C 长期持有（需要时用 cgo.Handle）
- [ ] C 返回码/errno 已检查并映射成 Go error
- [ ] 链接方式（静态/动态）已确认，目标环境可运行

## 常见病灶

| 病灶 | 风险 | 修正方式 |
|------|------|----------|
| C.CString 后忘记 C.free | 内存泄漏（每次调用漏一块） | defer C.free 紧跟其后 |
| 把 Go 指针存进 C 结构长期持有 | GC 移动后野指针、运行时 panic | 用 cgo.Handle，或只在调用期传 |
| preamble 与 import "C" 间有空行 | 注释不被当作 preamble，编译报错 | 删空行，注释紧贴 import "C" |
| CGO_ENABLED=0 编译 | undefined: C.xxx，构建失败 | 显式 CGO_ENABLED=1，配好工具链 |
| 只测动态链接就发布 | 目标机缺 .so 起不来 | 明确链接方式，静态或随包分发库 |
| 热路径逐次 Go→C 调用 | 栈切换开销放大 | 批量跨界，一次进出处理多条 |

## 输出模板

```text
【C 库定位】头文件 / 链接库 / pkg-config 名
【#cgo 配置】CFLAGS + LDFLAGS 或 pkg-config
【类型映射】涉及的 C↔Go 类型与转换点
【内存管理】CString/CBytes 分配点 + 对应 free
【错误处理】返回码/errno → Go error 映射
【链接验证】CGO_ENABLED=1 build + 静态/动态确认
```
