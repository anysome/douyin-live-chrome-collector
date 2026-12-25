# Go CGO Development 示例与参考

## 典型触发语句

- “帮吾用 CGO 调 sqlite3，Go 里 import "C" 怎么配 #cgo？”
- “这个 C 库有头文件和 .so，怎么在 Go 里链接调用？”
- “C.CString 之后要不要释放？内存怎么管？”
- “pkg-config 怎么在 #cgo 里用，比如 libavcodec？”
- “CGO_ENABLED=0 编译报 undefined: C.xxx，怎么回事？”
- “Go 里怎么把 []byte 传给 C，再把结果拿回来？”

## 推荐输入信息

开始执行前，最好提供：

- 目标 C 库：名称、头文件、链接库（或 pkg-config 名，如 `sqlite3`/`libavcodec`）
- 链接方式偏好：动态（默认）还是静态（发布/容器场景）
- 目标平台：Linux/macOS/Windows；是否需要跨平台（跨平台走 `go-cgo-cross-build`）
- 是否自己写 C/C++ 封装（是则走 `go-cgo-c-binding`），还是纯调现成库
- 调用频率：是否热路径（决定要不要批量跨界降开销）

## 示例输出骨架

```markdown
【C 库定位】
- 库: sqlite3
- 头文件: sqlite3.h
- pkg-config: sqlite3（自动填 CFLAGS/LDFLAGS）

【#cgo 配置】
#cgo pkg-config: sqlite3
#include <sqlite3.h>
#include <stdlib.h>

【类型映射】
- 路径 string → *C.char（C.CString）
- 句柄 *C.sqlite3（出参 &db）
- 返回码 C.int（比对 C.SQLITE_OK）

【内存管理】
- C.CString(path) → defer C.free(unsafe.Pointer(cPath))
- sqlite3_exec 的 errMsg → C.free（sqlite 分配）

【错误处理】
- rc != C.SQLITE_OK → C.GoString(C.sqlite3_errmsg(db)) 转 error

【链接验证】
- CGO_ENABLED=1 go build
- 动态链接，运行环境需 libsqlite3
```

## 常见误区

- **C.CString 泄漏**：`C.CString` 返回的是 C 堆内存，Go GC 不回收；忘记 `C.free` 每次调用都漏一块，循环里尤其致命。规则：CString/CBytes 后 `defer C.free(unsafe.Pointer(...))` 立即跟上。
- **传 Go 指针给 C 长期持有**：把 `unsafe.Pointer(&goObj)` 存进 C 结构体供后续回调用，GC 移动对象后变野指针，运行时 panic。要跨调用持有请用 `runtime/cgo.Handle`。
- **CGO_ENABLED=0 编译失败**：报 `undefined: C.xxx`。CGO 默认在交叉编译时被关。显式 `CGO_ENABLED=1` 并确保有 C 工具链（gcc/clang）与目标库。
- **preamble 与 import "C" 之间有空行**：那段注释就不再被当作 C preamble，`#include` 失效，编译报错。注释块必须紧贴 `import "C"`。
- **import "C" 被合并进 import 组**：`import "C"` 是伪包，必须单独成行，不能塞进 `import ( ... )`。
- **只测动态链接就发布**：本机有 `.so` 跑得好，目标机（精简容器）没有就起不来。发布前明确链接方式，静态化或随包分发 `.so`。
- **别人分配的内存按自己习惯 free**：不同 C 库有各自的 free 约定（如 sqlite 的错误串、ffmpeg 的 `av_free`）。谁分配、按它文档的方式释放，别一律 `C.free`。

## 协同路由

- 需要**封装自写的 C/C++**（写 `.c`/`.cpp`、`extern "C"`、组织头文件、C→Go 回调）→ `go-cgo-c-binding`
- 需要**跨平台构建**（配 `CC`/`CXX` 交叉工具链、musl 纯静态、多平台发布）→ `go-cgo-cross-build`
- 需要把 **C 错误码/errno 系统化映射**成 Go error 语义 → `go-error-handling`
