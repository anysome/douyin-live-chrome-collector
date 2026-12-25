# Go CGO C/C++ Binding 模式细节

SKILL.md 设计拆分的完整代码块下沉于此，需要具体写法时复用。所有示例假设已掌握 CGO 基础构建（`#cgo CFLAGS/LDFLAGS`、链接静态/动态库），基础部分见 `go-cgo-development`。

---

## 1. `extern "C"` 包装 C++ 类

C++ 编译器会对函数名做 name mangling，Go 只认 C ABI。做法：头文件里只暴露 C 函数与不透明指针，C++ 对象藏在 `.cpp` 实现里。

**calc.h（C 头，Go 直接引用）**

```c
#ifndef CALC_H
#define CALC_H

#ifdef __cplusplus
extern "C" {
#endif

// 前向声明的不透明句柄，Go 侧只持指针，不知道内部结构
typedef struct Calculator Calculator;

Calculator* calc_new(int base);      // 构造：返回堆上句柄
void        calc_free(Calculator*);  // 析构：配对释放
int         calc_add(Calculator*, int x);  // 方法：句柄 + 参数

#ifdef __cplusplus
}
#endif

#endif
```

**calc.cpp（C++ 实现，隐藏 C++ 类型）**

```cpp
#include "calc.h"

// 真正的 C++ 类，对 Go 完全不可见
class CalculatorImpl {
public:
    explicit CalculatorImpl(int base) : acc_(base) {}
    int add(int x) { acc_ += x; return acc_; }
private:
    int acc_;
};

extern "C" {

// reinterpret_cast 在 C++ 对象与 opaque C 句柄间转换
Calculator* calc_new(int base) {
    return reinterpret_cast<Calculator*>(new CalculatorImpl(base));
}

void calc_free(Calculator* c) {
    delete reinterpret_cast<CalculatorImpl*>(c);  // 谁 new 谁 delete
}

int calc_add(Calculator* c, int x) {
    return reinterpret_cast<CalculatorImpl*>(c)->add(x);
}

} // extern "C"
```

要点：头文件用 `#ifdef __cplusplus` 双语言兼容；C++ 类型（class、std::string、模板）绝不出现在头文件签名里，否则 Go 无法解析。

---

## 2. opaque 句柄接口的 Go 封装

Go 侧把 `*C.Calculator` 包成一个 Go 类型，create/destroy 配对，可挂 finalizer 兜底。

```go
package calc

/*
#include "calc.h"
*/
import "C"

import "runtime"

// Calculator 封装 C 侧的 opaque 句柄，对上层暴露 Go 风格 API
type Calculator struct {
    ptr *C.Calculator // 只持句柄指针，绝不访问内部字段
}

// New 构造计算器；每个 New 都必须有配对的 Close
func New(base int) *Calculator {
    c := &Calculator{ptr: C.calc_new(C.int(base))}
    // finalizer 只是兜底，正确做法仍是显式 Close
    runtime.SetFinalizer(c, (*Calculator).Close)
    return c
}

// Add 调用 C 侧方法
func (c *Calculator) Add(x int) int {
    return int(C.calc_add(c.ptr, C.int(x)))
}

// Close 释放 C 侧资源；幂等，可重复调用
func (c *Calculator) Close() {
    if c.ptr != nil {
        C.calc_free(c.ptr)
        c.ptr = nil
        runtime.SetFinalizer(c, nil) // 已显式释放，撤掉 finalizer
    }
}
```

字符串跨边界：

```go
// Go -> C：C.CString 在 C 堆分配，必须 defer free
cs := C.CString(goStr)
defer C.free(unsafe.Pointer(cs))
C.some_func(cs)

// C -> Go：C.GoString 拷贝到 Go 堆，之后 C 内存可各自管理
result := C.GoString(C.get_name(c.ptr))
```

---

## 3. C→Go 回调：`//export` + gateway 完整例

C 侧持函数指针，Go 侧用 `//export` 导出符号。gateway 负责在 C→Go 边界 recover 住 panic（panic 不能穿 C 栈）。

**worker.h**

```c
#ifndef WORKER_H
#define WORKER_H

// C 侧回调类型：携带一个 user data 指针（用来带 Go 侧上下文）
typedef void (*progress_cb)(int percent, void* user_data);

void run_job(progress_cb cb, void* user_data);

#endif
```

**worker.c**

```c
#include "worker.h"

void run_job(progress_cb cb, void* user_data) {
    for (int i = 0; i <= 100; i += 50) {
        if (cb) cb(i, user_data);  // 每步回调，把 user_data 原样回传
    }
}
```

**callback.go**

```go
package job

/*
#include "worker.h"

// goProgress 是 Go 导出的符号；这里声明成 C 可见
extern void goProgress(int percent, void* user_data);

// C 侧 gateway：把 Go 函数地址包成 C 函数指针传下去
static void run_job_bridge(void* user_data) {
    run_job(goProgress, user_data);
}
*/
import "C"

import (
    "runtime/cgo"
    "unsafe"
)

// ProgressFunc 是 Go 侧回调签名
type ProgressFunc func(percent int)

//export goProgress
// goProgress 是 C 调回 Go 的 gateway：
//   1. 从 user_data(cgo.Handle) 取回 Go 回调
//   2. defer recover 拦住 panic，绝不让它穿过 C 栈
func goProgress(percent C.int, userData unsafe.Pointer) {
    defer func() {
        if r := recover(); r != nil {
            // 记录/吞掉 panic；若放任 panic 穿 C 栈，运行时直接崩
            _ = r
        }
    }()
    h := cgo.Handle(userData)
    fn := h.Value().(ProgressFunc)
    fn(int(percent))
}

// Run 注册 Go 回调并驱动 C 侧任务
func Run(fn ProgressFunc) {
    h := cgo.NewHandle(fn) // 把 Go 回调包成句柄
    defer h.Delete()       // 用完释放，防泄漏
    C.run_job_bridge(unsafe.Pointer(h))
}
```

要点：`//export` 函数所在文件的 CGO preamble 里**不能**再定义 C 函数（编译器限制），gateway 的 C 代码要放在**另一个**含 preamble 的 Go 文件，或如上用 `static` 内联桥接。回调里访问共享状态要加锁，见 `go-concurrency`。

---

## 4. `cgo.Handle`（Go 1.17+）：携带 Go 对象过边界

**唯一安全**地把 Go 对象交给 C 当 user data 的方式。句柄是 `uintptr`，不含 Go 指针，不违反 pointer rules。

```go
import "runtime/cgo"

type Session struct {
    ID   string
    Data map[string]int
}

func register(s *Session) {
    // NewHandle 返回一个整数句柄，内部维护 handle->对象 映射
    h := cgo.NewHandle(s)
    defer h.Delete() // 生命周期结束必须 Delete，否则对象永不回收（内存泄漏）

    // 把句柄当 void* 传给 C；C 只是原样保管这个整数
    C.c_store_context(unsafe.Pointer(h))
    C.c_do_work()
}

//export goOnEvent
// C 回调时把句柄传回，Value() 取回原对象
func goOnEvent(userData unsafe.Pointer) {
    h := cgo.Handle(userData)
    s := h.Value().(*Session) // 类型断言回原 Go 对象
    s.Data["hits"]++
}
```

对照——**错误**做法（违反 pointer rules，会崩）：

```go
// ✗ 直接把 Go 指针当 user data 传给 C 存储
C.c_store_context(unsafe.Pointer(s)) // GC 可能移动/回收 s，之后 C 侧句柄悬垂
```

---

## 5. `runtime.Pinner`（Go 1.21+）：短期钉住 Go 内存

C 调用期间需要临时把 Go 内存指针交给 C，且要保证不被 GC 移动/回收——用 Pinner 钉住。适合**同步**调用（调用返回即 Unpin）。

```go
import "runtime"

func processBuffer(data []byte) {
    var pinner runtime.Pinner
    defer pinner.Unpin() // 调用结束解钉，让 GC 恢复管理

    if len(data) == 0 {
        return
    }
    // Pin 钉住底层数组首元素，防止 GC 在 C 调用期间移动它
    pinner.Pin(&data[0])

    // 此刻把指针交给 C 是安全的（C 调用同步返回前 data 不会被移动）
    C.c_consume((*C.uchar)(unsafe.Pointer(&data[0])), C.size_t(len(data)))
}
```

Pinner vs cgo.Handle 选型：

| 需求 | 用 |
|------|-----|
| C 同步调用期间借用 Go 内存（如传 buffer） | `runtime.Pinner` |
| C 长期保存、异步回调时取回 Go 对象 | `cgo.Handle` |
| 传的是纯值/C 内存，不含 Go 指针 | 都不需要，直接传 |

---

## 6. cgo pointer rules 对照表

核心红线：**传给 C 的 Go 内存，其自身不得含有指向 Go 内存的指针；C 也不得在调用返回后长期持有 Go 指针。**

| 传递内容 | 是否合法 | 说明 |
|----------|----------|------|
| Go `int` / `float` / 值类型 | ✅ | 纯值，无指针 |
| 指向不含 Go 指针的 Go struct 的指针（C 调用期间用） | ✅ | 同步调用期内有效，跨调用需 Pin |
| Go `[]byte` 的 `&data[0]`（同步调用 + Pin） | ✅ | 必须 Pin 防移动 |
| 含 Go 指针字段的 struct 指针传给 C | ✗ | 违规，cgocheck 报错 |
| Go slice / map / channel / func 本身传给 C 存储 | ✗ | 含内部 Go 指针，GC 后悬垂 |
| C 长期保存的 Go 对象指针 | ✗ | 用 `cgo.Handle` 代替 |
| `C.CString` / `C.malloc` 得到的 C 内存 | ✅ | C 内存，随便传，谁分配谁 free |

验证命令：

```bash
# cgocheck=1 默认开，运行时检测非法 Go 指针传递
GODEBUG=cgocheck=1 go test ./...

# cgocheck=2 更严格（深度扫描），慢但能抓偶发违规；排查崩溃时用
GODEBUG=cgocheck=2 go run .

# 注意：Go 1.21+ cgocheck 通过 GOEXPERIMENT/GODEBUG 语义微调，
# 但 cgocheck=1 作为默认防线始终生效
```
