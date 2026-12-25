# Go Generics 模式细节

SKILL.md 设计拆分的完整代码块下沉于此，需要具体写法时复用。所有示例基于 Go 1.21+（标准 `slices` / `maps` / `cmp` 已进标准库）。

## 1. type param 语法与 constraints

```go
// any：无约束，等价于 interface{}，只能做赋值/传递，不能比较或运算
func First[T any](s []T) (T, bool) {
    var zero T
    if len(s) == 0 {
        return zero, false
    }
    return s[0], true
}

// comparable：内建约束，支持 == / !=，可用作 map key
func Contains[T comparable](s []T, target T) bool {
    for _, v := range s {
        if v == target { // comparable 才允许 ==
            return true
        }
    }
    return false
}

// 自定义约束接口：约束"必须实现某方法"
type Stringer interface {
    String() string
}

func Join[T Stringer](items []T) string {
    parts := make([]string, len(items))
    for i, it := range items {
        parts[i] = it.String() // 约束保证 String() 存在
    }
    return strings.Join(parts, ",")
}

// ~ 底层类型近似：~int 匹配所有底层类型是 int 的具名类型（如 type Age int）
type Integer interface {
    ~int | ~int32 | ~int64 // 联合约束 + 底层类型近似
}

func Sum[T Integer](nums []T) T {
    var total T
    for _, n := range nums {
        total += n // 约束保证支持 +
    }
    return total
}
```

约束选择速查：

| 需求 | 约束 |
|------|------|
| 只传递/存储，不运算 | `any` |
| 需要 `==` 或作 map key | `comparable` |
| 需要大小比较（< >） | `cmp.Ordered`（1.21+） |
| 需要 `+ - * /` 等运算 | 自定义联合约束 + `~` |
| 需要特定方法 | 自定义约束接口 |

## 2. 泛型容器

```go
// Set：元素类型必须 comparable（要作 map key）
type Set[T comparable] struct {
    m map[T]struct{}
}

func NewSet[T comparable]() *Set[T] {
    return &Set[T]{m: make(map[T]struct{})}
}

func (s *Set[T]) Add(v T)      { s.m[v] = struct{}{} }
func (s *Set[T]) Has(v T) bool { _, ok := s.m[v]; return ok }
func (s *Set[T]) Len() int     { return len(s.m) }

// Stack：任意类型即可，约束用 any（不需要比较）
type Stack[T any] struct {
    items []T
}

func (s *Stack[T]) Push(v T) { s.items = append(s.items, v) }

func (s *Stack[T]) Pop() (T, bool) {
    var zero T
    if len(s.items) == 0 {
        return zero, false
    }
    top := s.items[len(s.items)-1]
    s.items = s.items[:len(s.items)-1]
    return top, true
}
```

要点：容器约束跟着操作走——需要 map key 就 `comparable`，只是存取就 `any`。别一律用 `any` 然后在方法里再断言，那等于没用泛型。

## 3. 泛型算法

```go
// Map：输入类型 T，输出类型 U，两个类型参数分离
func Map[T, U any](s []T, f func(T) U) []U {
    r := make([]U, len(s))
    for i, v := range s {
        r[i] = f(v)
    }
    return r
}

// Filter：只一个元素类型参数
func Filter[T any](s []T, keep func(T) bool) []T {
    r := make([]T, 0, len(s))
    for _, v := range s {
        if keep(v) {
            r = append(r, v)
        }
    }
    return r
}

// Reduce：累加器类型 U 与元素类型 T 分离
func Reduce[T, U any](s []T, init U, f func(U, T) U) U {
    acc := init
    for _, v := range s {
        acc = f(acc, v)
    }
    return acc
}

// 组合使用
nums := []int{1, 2, 3, 4}
even := Filter(nums, func(n int) bool { return n%2 == 0 }) // [2 4]
sq := Map(even, func(n int) int { return n * n })          // [4 16]
sum := Reduce(sq, 0, func(a, b int) int { return a + b })  // 20
```

## 4. 标准库 slices / maps / cmp（优先复用）

```go
import (
    "cmp"
    "maps"
    "slices"
)

// slices：排序、查找、聚合——不要自己重写
nums := []int{3, 1, 2}
slices.Sort(nums)                         // 原地排序，元素需 cmp.Ordered
i, ok := slices.BinarySearch(nums, 2)     // 二分查找
has := slices.Contains(nums, 2)           // 存在性判断
idx := slices.Index(nums, 2)              // 首个下标
maxV := slices.Max(nums)                  // 最大值

// SortFunc：自定义比较，结构体排序
type User struct{ Name string; Age int }
users := []User{{"b", 30}, {"a", 20}}
slices.SortFunc(users, func(a, b User) int {
    return cmp.Compare(a.Age, b.Age) // cmp.Compare 返回 -1/0/1
})

// maps：键值提取与克隆
m := map[string]int{"a": 1, "b": 2}
keys := slices.Collect(maps.Keys(m))   // 1.23+：iter.Seq → slice
cloned := maps.Clone(m)                // 浅拷贝

// cmp：比较与零值兜底
r := cmp.Compare(1, 2)          // -1
v := cmp.Or("", "fallback")     // "fallback"（返回首个非零值，1.22+）
```

判断口诀：排序/查找/去重/键值操作，先翻 `slices` 和 `maps` 有没有现成的，有就别造轮子。

## 5. constraints 包

```go
// ✅ 1.21+ 优先用标准 cmp.Ordered
import "cmp"

func Max[T cmp.Ordered](a, b T) T {
    if a > b {
        return a
    }
    return b
}

// ⚠️ x/exp/constraints 是泛型早期产物，标准库已覆盖 Ordered
// 仍需要 Integer / Float / Signed 等细分约束时才引入
import "golang.org/x/exp/constraints"

func SumFloat[T constraints.Float](s []T) T {
    var total T
    for _, v := range s {
        total += v
    }
    return total
}

// 自定义约束收敛在一处，别散落
type Number interface {
    ~int | ~int64 | ~float64
}
```

## 6. 接口 vs 泛型对比

```go
// 场景 A：运行时不同实现 → 用接口
// 每种 Shape 有各自的 Area 算法，运行时多态
type Shape interface {
    Area() float64
}
func TotalArea(shapes []Shape) float64 { // 接口切片，异构实现
    var sum float64
    for _, s := range shapes {
        sum += s.Area()
    }
    return sum
}

// 场景 B：同一逻辑作用于不同类型 → 用泛型
// 逻辑完全一样，只是类型不同，编译期同构
func Sum[T cmp.Ordered](s []T) T { // int / float64 / string 共用一份
    var total T
    for _, v := range s {
        total += v
    }
    return total
}
```

| 维度 | 接口 | 泛型 |
|------|------|------|
| 多态时机 | 运行时（动态派发） | 编译期（单态化） |
| 适用 | 不同类型不同行为 | 不同类型相同逻辑 |
| 类型信息 | 擦除为接口类型 | 完整保留具体类型 |
| 性能 | 有装箱/接口调用开销 | 无装箱，接近手写 |
| 反例 | 把同构逻辑塞进接口 → 到处断言 | 把异构行为塞进泛型 → 约束爆炸 |
