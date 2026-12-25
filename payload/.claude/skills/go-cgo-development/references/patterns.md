# Go CGO Development 模式细节

SKILL.md 设计拆分的完整代码块与对照表下沉于此，需要具体写法时复用。全部真实可编译（配好 C 库前提下）。

## C↔Go 类型映射表

| C 类型 | Go 侧 (`C.` 前缀) | 对应原生 Go | 说明 |
|--------|-------------------|-------------|------|
| `int` | `C.int` | `int` | 需显式 `int(x)` / `C.int(x)` 转换 |
| `unsigned int` | `C.uint` | `uint` | |
| `long` | `C.long` | `int64`（多数平台） | 宽度依平台 |
| `char` | `C.char` | `byte` | |
| `char*` | `*C.char` | — | C 字符串指针，配 CString/GoString |
| `double` | `C.double` | `float64` | |
| `float` | `C.float` | `float32` | |
| `size_t` | `C.size_t` | `uintptr` | 长度/大小类型 |
| `void*` | `unsafe.Pointer` | — | 通用指针桥梁 |
| `struct X` | `C.struct_X` | — | 结构体带 `struct_` 前缀 |
| `enum E` | `C.enum_E` | — | |

> 关键：Go 与 C 类型**不自动互转**，跨界一律显式转换。`C.int(goInt)` 进，`int(cInt)` 出。

## #cgo 指令与 pkg-config

```go
package sqlitewrap

/*
#cgo pkg-config: sqlite3
#include <sqlite3.h>
#include <stdlib.h>
*/
import "C"
```

pkg-config 自动展开为 CFLAGS/LDFLAGS。手动指定则：

```go
/*
#cgo CFLAGS: -I/usr/local/include
#cgo LDFLAGS: -L/usr/local/lib -lsqlite3
#cgo linux LDFLAGS: -ldl
#cgo darwin LDFLAGS: -framework CoreFoundation
#include <sqlite3.h>
#include <stdlib.h>
*/
import "C"
```

要点：

- preamble 注释块**紧贴** `import "C"`，中间无空行
- `#include <stdlib.h>` 几乎必备——`C.free` 来自它
- `import "C"` 单独一行，不可并入其它 `import (...)`

## C.CString / defer C.free 模式

```go
// Go string → C char*，用完必须释放
func printFromC(s string) {
	cstr := C.CString(s)          // 堆分配 C 内存
	defer C.free(unsafe.Pointer(cstr)) // 紧跟其后，不可省
	C.puts(cstr)                  // 调用 C 函数
}

// C char* → Go string
func readFromC(cstr *C.char) string {
	return C.GoString(cstr) // 读到 \0；含 \0 的用 GoStringN(cstr, n)
}

// []byte 往返
func roundTripBytes(b []byte) []byte {
	cbuf := C.CBytes(b)                     // 堆分配
	defer C.free(cbuf)                      // 需释放
	return C.GoBytes(cbuf, C.int(len(b)))   // 拷回 Go（含拷贝）
}
```

> 铁律：`C.CString` 和 `C.CBytes` 的返回值，Go GC **不管**。每一个成功分配，都要有一个 `C.free`。defer 是最稳的写法。

## 调用 sqlite3 完整小例（open + exec）

```go
package main

/*
#cgo pkg-config: sqlite3
#include <sqlite3.h>
#include <stdlib.h>
*/
import "C"

import (
	"errors"
	"fmt"
	"unsafe"
)

// openDB 打开（或创建）一个 sqlite 数据库文件，返回句柄。
// 调用方负责最终 C.sqlite3_close。
func openDB(path string) (*C.sqlite3, error) {
	cPath := C.CString(path)
	defer C.free(unsafe.Pointer(cPath)) // 路径字符串用完即释

	var db *C.sqlite3
	rc := C.sqlite3_open(cPath, &db) // 出参 db 接收句柄
	if rc != C.SQLITE_OK {
		msg := C.GoString(C.sqlite3_errmsg(db)) // 取错误文本
		C.sqlite3_close(db)                     // 失败也要关，防泄漏
		return nil, fmt.Errorf("sqlite open: %s", msg)
	}
	return db, nil
}

// exec 执行一条不返回结果集的 SQL（DDL / INSERT 等）。
func exec(db *C.sqlite3, sql string) error {
	cSQL := C.CString(sql)
	defer C.free(unsafe.Pointer(cSQL))

	var errMsg *C.char // sqlite 会分配错误串，需我们 free
	rc := C.sqlite3_exec(db, cSQL, nil, nil, &errMsg)
	if rc != C.SQLITE_OK {
		defer C.free(unsafe.Pointer(errMsg)) // sqlite 分配的，必须释放
		return errors.New(C.GoString(errMsg))
	}
	return nil
}

func main() {
	db, err := openDB("demo.db")
	if err != nil {
		panic(err)
	}
	defer C.sqlite3_close(db) // 句柄最终关闭

	if err := exec(db, "CREATE TABLE IF NOT EXISTS t(id INTEGER PRIMARY KEY, name TEXT);"); err != nil {
		panic(err)
	}
	if err := exec(db, "INSERT INTO t(name) VALUES('cgo');"); err != nil {
		panic(err)
	}
	fmt.Println("ok")
}
```

编译运行：

```bash
CGO_ENABLED=1 go run .   # 需本机装有 sqlite3 开发包(libsqlite3-dev / brew install sqlite)
```

> 注意 `errMsg`：`sqlite3_exec` 自己分配的错误串，**不是 CString 分配的**，但同样归你 free。谁给你的内存、按它的约定释放。

## cgo.Handle：安全传 Go 对象给 C（1.17+）

```go
/*
extern void goCallback(uintptr_t h); // C 侧回调，参数是 handle
*/
import "C"
import "runtime/cgo"

func register(obj *MyState) {
	h := cgo.NewHandle(obj)   // Go 对象 → 稳定 handle（不受 GC 移动影响）
	C.goCallback(C.uintptr_t(h))
	// C 用完后：h.Delete() 释放，否则泄漏
}

//export onCallback
func onCallback(h C.uintptr_t) {
	obj := cgo.Handle(h).Value().(*MyState) // handle → 原对象
	_ = obj
}
```

> 为什么不传裸 `unsafe.Pointer(obj)` 给 C 长期持有？Go GC 会移动对象，裸指针会变野指针。`cgo.Handle` 是官方安全通道。

## 静态 vs 动态链接对照表

| 维度 | 动态链接（默认） | 静态链接 |
|------|------------------|----------|
| 配置 | `-lsqlite3` | 链接 `.a`，或 `-Wl,-Bstatic` / musl 工具链 |
| 产物体积 | 小 | 大（库打进二进制） |
| 运行依赖 | 目标机需装 `.so`/`.dylib`/`.dll` | 自包含，无外部库依赖 |
| 部署 | 需保证运行环境有库 | 单文件即走，适合容器/发布 |
| 升级库 | 换 `.so` 即可 | 需重新编译整个二进制 |
| 许可证 | 影响小 | 静态打入需留意 GPL 等传染性 |
| CGO 注意 | glibc 动态链接常见 | 纯静态需 musl（见 `go-cgo-cross-build`） |

典型静态链接（Linux + musl，跨平台细节见 `go-cgo-cross-build`）：

```bash
CGO_ENABLED=1 CC=musl-gcc \
  go build -ldflags '-linkmode external -extldflags "-static"' -o app .
```

## 错误处理：errno 取法

```go
/*
#include <errno.h>
#include <string.h>
*/
import "C"

// 某些 C 库失败时不返回错误码，而是设置 errno。
func doSyscallLike() error {
	rc := C.some_c_call()
	if rc < 0 {
		e := C.int(C.errno)                  // 读 errno
		return fmt.Errorf("failed: %s", C.GoString(C.strerror(e)))
	}
	return nil
}
```

> errno 有并发陷阱：Go 的 goroutine 会在线程间迁移，读 errno 要紧贴出错的 C 调用之后，中间别插入其它可能改 errno 的调用。更稳的库会用返回码而非 errno。
