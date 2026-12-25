# Go Performance 模式细节

SKILL.md 设计拆分的完整命令与代码块下沉于此，需要具体写法时复用。所有代码均带中文注释。

## 1. 逃逸分析

```bash
# 打印逃逸决策：变量为何逃逸到堆
go build -gcflags='-m' ./...
# 更详细（-m -m 打印两级原因）
go build -gcflags='-m -m' ./pkg/hot
# 只看某个包，过滤噪音
go build -gcflags='-m' ./pkg/hot 2>&1 | grep 'escapes to heap'
```

常见逃逸原因与对策：

```go
// ❌ 返回局部变量指针 → 逃逸到堆
func newUser() *User {
    u := User{Name: "a"} // moved to heap: u
    return &u
}

// ✅ 若调用方只读且生命周期短，返回值而非指针，让其留栈
func newUser() User {
    return User{Name: "a"} // 栈分配，零 GC 成本
}

// ❌ 接口装箱导致逃逸：fmt 的 ...interface{} 会让参数逃逸
func log(v int) { fmt.Println(v) } // v escapes to heap

// ❌ 闭包捕获引用 → 被捕获变量逃逸
func counter() func() int {
    n := 0            // escapes：被闭包捕获
    return func() int { n++; return n }
}
```

判断准则：栈分配随函数返回自动回收、零 GC 参与；能留栈就别上堆。逃逸不是错，但热路径上的高频逃逸是 GC 压力主因。

## 2. 内存优化

### sync.Pool 复用临时对象

```go
// 复用大缓冲区，降低高频分配与 GC 压力
var bufPool = sync.Pool{
    New: func() any { return new(bytes.Buffer) }, // 池空时新建
}

func handle(w io.Writer, data []byte) {
    buf := bufPool.Get().(*bytes.Buffer)
    buf.Reset()                 // ⚠ 关键：取出必重置，防上次残留状态污染
    defer bufPool.Put(buf)      // 用完归还
    buf.Write(data)
    buf.WriteTo(w)
}
```

`sync.Pool` 铁律：只放**无状态**临时对象，取出后必须 `Reset`；GC 时池会被清空，不能当持久缓存。

### 预分配容量

```go
// ❌ 未知容量，append 触发多次扩容 + 拷贝
s := []int{}
for i := 0; i < n; i++ { s = append(s, i) }

// ✅ 已知规模，一次到位，零扩容
s := make([]int, 0, n)             // 预留 cap=n
m := make(map[string]int, n)       // map 同样可预分配
```

### struct 字段对齐减 padding

```go
// ❌ 字段乱序，编译器插入 padding，占 24 字节
type Bad struct {
    a bool  // 1 字节 + 7 padding
    b int64 // 8
    c bool  // 1 字节 + 7 padding
}

// ✅ 按大小降序排列，占 16 字节
type Good struct {
    b int64 // 8
    a bool  // 1
    c bool  // 1 + 6 padding
}
// 用 `go vet -fieldalignment` 或 fieldalignment 工具自动检测
```

### 减少 []byte ↔ string 拷贝

```go
// 只读遍历时避免 []byte(s) 的拷贝分配；大数据热路径可用 unsafe 零拷贝转换
// （unsafe 仅在确认字节不被后续修改时使用，否则会破坏 string 不可变约束）
b := unsafe.Slice(unsafe.StringData(s), len(s)) // Go 1.20+ 官方推荐写法
```

## 3. GC 调优

```bash
# GOGC：触发 GC 的堆增长比例，默认 100（堆翻倍时 GC）
# 调高减少 GC 频率、换取更多内存占用
GOGC=200 ./app          # 更少 GC，更高内存
GOGC=off ./app          # 关闭比例触发，只靠 GOMEMLIMIT 兜底

# GOMEMLIMIT：软内存上限（Go 1.19+），逼近时强制 GC，防容器 OOM
GOMEMLIMIT=512MiB ./app

# 容器内推荐组合：GOGC 控节奏，GOMEMLIMIT 设为容器 limit 的 ~90% 兜底
GOGC=100 GOMEMLIMIT=900MiB ./app   # 容器 limit=1GiB
```

代码内设置：

```go
import "runtime/debug"

debug.SetGCPercent(200)              // 等价 GOGC=200
debug.SetMemoryLimit(512 << 20)      // 等价 GOMEMLIMIT=512MiB
```

观察 GC 行为：

```bash
GODEBUG=gctrace=1 ./app   # 每次 GC 打印耗时、堆大小、回收量
```

## 4. benchmark 驱动

```go
func BenchmarkEncode(b *testing.B) {
    data := makeData()   // 准备开销，不计入
    b.ReportAllocs()     // 报告 B/op 与 allocs/op
    b.ResetTimer()       // ⚠ 重置计时器，排除准备阶段
    for i := 0; i < b.N; i++ {
        _ = Encode(data)
    }
}
```

```bash
# 跑基线，多次采样存文件（benchstat 需要多组样本才能算显著性）
go test -run=^$ -bench=BenchmarkEncode -benchmem -count=10 ./pkg > old.txt
# 优化后再跑一遍
go test -run=^$ -bench=BenchmarkEncode -benchmem -count=10 ./pkg > new.txt
# 统计对比：看 delta 与 p 值，p<0.05 才算显著
go install golang.org/x/perf/cmd/benchstat@latest
benchstat old.txt new.txt
```

`benchstat` 输出关注：`ns/op`（时间）、`B/op`（每次操作分配字节）、`allocs/op`（每次操作分配次数）三项的变化与 `±` 波动。

## 5. pprof 深度诊断

六类 profile 各自场景：

| profile | 采集什么 | 用于诊断 |
|---------|----------|----------|
| `cpu` | CPU 时间分布 | 计算热点、找最耗 CPU 的函数 |
| `heap` (inuse) | 当前存活对象 | 内存占用高、疑似泄漏 |
| `heap` (alloc) | 累计分配 | GC 压力大、高频分配来源 |
| `goroutine` | goroutine 栈 | goroutine 泄漏、阻塞堆积 |
| `mutex` | 锁竞争 | 锁争用严重（需 `SetMutexProfileFraction`） |
| `block` | 阻塞事件 | channel/锁阻塞（需 `SetBlockProfileRate`） |

采集与分析（端点接线归 `go-observability`，此处讲用法）：

```go
import _ "net/http/pprof" // 注册 /debug/pprof/* 到默认 mux
// mutex/block 需显式开启采样
runtime.SetMutexProfileFraction(5) // 采样 1/5 的锁竞争事件
runtime.SetBlockProfileRate(1)     // 采样所有阻塞事件（生产慎用，有开销）
```

```bash
# 采 30s CPU profile 并进入交互
go tool pprof http://localhost:6060/debug/pprof/profile?seconds=30
# 采存活堆
go tool pprof http://localhost:6060/debug/pprof/heap
# 直接开火焰图 Web UI（需 graphviz）
go tool pprof -http=:8080 http://localhost:6060/debug/pprof/profile?seconds=30

# pprof 交互常用命令
# top       —— 按累计耗时/分配排前 N
# list Func —— 逐行标注某函数的开销
# web       —— 生成调用图（svg）
# -diff_base old.pb.gz new.pb.gz  —— 两份 profile 对比，看优化前后差异
```

trace 看调度/GC/阻塞时间线：

```bash
go tool pprof -diff_base=before.pb.gz after.pb.gz   # 分配对比
curl -o trace.out http://localhost:6060/debug/pprof/trace?seconds=5
go tool trace trace.out   # 浏览器看 goroutine 调度、GC、系统调用时间线
```

## 6. 热路径优化

### 观察内联决策

```bash
# 看哪些函数被内联，哪些因太大/含 defer 未内联
go build -gcflags='-m' ./pkg/hot 2>&1 | grep -i inline
# can inline f          → 已内联
# cannot inline g: ...  → 未内联及原因（函数体过大、含 range/defer 等）
```

小函数内联可省调用开销；热路径上避免让关键小函数因 `defer` 或过大而失去内联资格。

### 消除接口装箱

```go
// ❌ 热循环里用 interface{} 传值 → 每次装箱分配
func sum(vals []interface{}) int { /* 每个 int 装箱逃逸 */ }

// ✅ 用具体类型或泛型，零装箱
func sum(vals []int) int { ... }
func sumG[T ~int | ~int64](vals []T) T { ... } // 泛型单态化，无装箱
```

### 边界检查消除（BCE）

```go
// ✅ 提前给编译器"长度证明"，消除循环内重复边界检查
func clear(s []byte) {
    _ = s[len(s)-1] // 一次性证明索引合法，后续访问免检查
    for i := range s {
        s[i] = 0
    }
}
```

### PGO（Go 1.21+）

```bash
# 1. 采集生产/基准 CPU profile
go tool pprof -proto ... > default.pgo   # 放到 main 包目录
# 2. 构建时自动读取 default.pgo，指导内联与去虚拟化
go build ./...   # 默认启用 PGO，热点函数获得更激进内联
```
