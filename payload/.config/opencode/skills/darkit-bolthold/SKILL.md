---
name: darkit-bolthold
description: >-
  Use this skill whenever writing, reviewing, or debugging Go code that uses the
  bolthold module (github.com/timshannon/bolthold) — a BoltDB (bbolt) wrapper that
  adds indexing, a query builder, a chained expression DSL, and a generic
  TypedStore[T]. Trigger on: opening a bolthold store, defining indexed models,
  CRUD on an embedded key/value DB, building queries with Where/And/Or, the
  Expr/Column/ExprFromConditions expression DSL, generic type-safe access via
  Typed[T], range-over-func iteration over query results, or composing multiple
  operations into one bolt transaction. Also use it when someone mentions bolthold,
  boltholdIndex/boltholdKey tags, "embedded Go database with queries", or wants a
  typed layer over BoltDB. Prefer this skill over hand-rolling bbolt bucket code.
license: MIT
user-invocable: true
disable-model-invocation: false
---

# darkit-bolthold

`bolthold` (`github.com/timshannon/bolthold`) 是对 `go.etcd.io/bbolt` 的封装：在纯 KV 之上
加了**结构体索引、查询构造器、链式表达式 DSL** 和**泛型 `TypedStore[T]`**。它把数据以 Gob（默认）
编码存进以类型名命名的 bucket，并按 struct tag 维护二级索引。

适用场景：需要一个**嵌入式、零依赖服务、可查询**的本地数据库，又不想手写 bbolt 的 bucket/cursor 样板。

> 本模块要求 Go 1.25+（`go.mod` 的 go 指令）；range-over-func 迭代器需要 Go 1.23+。

## 快速上手

```go
import (
    "github.com/timshannon/bolthold"
    bolt "go.etcd.io/bbolt"
)

type User struct {
    ID      uint64 `boltholdKey:"ID"`      // 主键：Get/Find 时自动回填
    Name    string
    Email   string `boltholdUnique:"Email"` // 唯一索引
    Country string `boltholdIndex:"Country"`// 普通二级索引
    Age     int
    Tags    []string `boltholdSliceIndex:"Tags"` // 切片元素级索引
}

store, err := bolthold.Open("data.db", 0o600, nil)
if err != nil { /* ... */ }
defer store.Close()

_ = store.Insert(1, User{ID: 1, Name: "seal", Country: "CN", Age: 20})

var adults []User
_ = store.Find(&adults, bolthold.Where("Age").Ge(18).And("Country").Eq("CN"))
```

**首选泛型层**（更简单、更安全，见下文）：

```go
users := bolthold.Typed[User](store)
adults, err := users.Find(bolthold.Where("Age").Ge(18))
```

## 关键约束（先读，避免踩坑）

- **字段名必须首字母大写（导出）**。查询里引用的字段名就是 struct 字段名；引用小写/未导出字段会 **panic**
  （Gob 只编码导出字段）。查询字段名大小写敏感。
- **主键** 用 `boltholdKey` tag 标记的字段承载；`Get`/`Find`/`FindOne` 会把 key 解码回该字段。
  写入时的 key 与结构体字段各自独立，请保持一致。
- **Insert vs Upsert**：`Insert` 遇到已存在的 key 返回 `ErrKeyExists`；要覆盖用 `Upsert`；
  只改已存在记录用 `Update`（不存在则 `ErrNotFound`）。唯一索引冲突返回 `ErrUniqueExists`。
- **数据类型参数**：非泛型的 `Delete`/`Count`/`Find` 需要一个该类型的样例值或指针（用于定位 bucket）。
  泛型层 `TypedStore[T]` 免去这一步。
- **panic vs error**：面向**外部/动态输入**的 `ExprFromConditions` 会返回 error；而 programmatic
  的构造器（如 `Column("F").In()` 不传值、`Skip(负数)`）是 fail-fast **panic**，用于暴露编程错误。
- **表达式优先级**：链式 `AndWhere/OrWhere` 混用**不遵循 SQL 优先级**，`AND` 会分配到之前累积的所有
  `OR` 分支上。要精确控制优先级，请用 `Group(...)` 显式分组（见「表达式 DSL」）。

## 打开数据库

```go
// 方式一：Options
store, err := bolthold.Open("data.db", 0o600, &bolthold.Options{
    Encoder: bolthold.DefaultEncode, // 默认 Gob；可换 JSON 等
    Decoder: bolthold.DefaultDecode,
})

// 方式二：函数式选项（推荐）
store, err := bolthold.OpenWith("data.db", 0o600,
    bolthold.WithEncoder(json.Marshal),
    bolthold.WithDecoder(json.Unmarshal),
    bolthold.WithBoltOptions(&bolt.Options{Timeout: time.Second}),
)
```

`store.Bolt()` 取回底层 `*bolt.DB`；`store.Close()` 关闭。

## 非泛型 Store CRUD

| 方法 | 说明 |
| :--- | :--- |
| `Insert(key, data)` | 写入，key 已存在 → `ErrKeyExists` |
| `Upsert(key, data)` | 写入或覆盖 |
| `Update(key, data)` | 覆盖已存在记录，不存在 → `ErrNotFound` |
| `Get(key, &result)` | 按键读取，未命中 → `ErrNotFound` |
| `Delete(key, dataType)` | 按键删除（`dataType` 传类型样例） |

每个方法都有 `Tx*`（传入自己的 `*bolt.Tx`）与 `*InBucket`/`*IntoBucket`/`*FromBucket` 变体，
用于事务组合或嵌套 bucket。

## 查询构造器

```go
q := bolthold.Where("Age").Ge(18).
    And("Country").Eq("CN").
    Or(bolthold.Where("Name").Like("admin%")).
    SortBy("Age").Reverse().
    Skip(10).Limit(20).
    Index("Country").                 // 强制走某个索引
    WithContext(ctx)                  // 可取消/超时

var out []User
_ = store.Find(&out, q)               // 追加到 out（不清空）
_ = store.FindOne(&one, q)            // 单条，未命中 ErrNotFound
n, _ := store.Count(User{}, q)
_ = store.ForEach(q, func(u *User) error { /* 流式，省内存 */ return nil })
```

Criterion 操作符（`Where("F").Xxx(...)`）：
`Eq` `Ne` `Gt` `Ge` `Lt` `Le` `In` `Between` `HasKey` `RegExp` `Like` `NotLike`
`IsNil` `IsNull` `Contains` `ContainsAll` `ContainsAny` `MatchFunc`，以及 `Not()` 前缀取反。
字段间比较用 `bolthold.Field("OtherField")` 作为比较值。完整语义见 `references/api.md`。

## 表达式 DSL（链式 + 数据驱动）

链式构造，`Build()` 生成 `*Query`；内部自动化简为析取范式（OR of AND）：

```go
expr := bolthold.Expr().
    Where("Country").Eq("CN").         // 语法糖 = AndWhere
    AndWhere("Age").Ge(18).
    OrWhere("Name").Eq("seal")

// 精确优先级用 Group：注意 AndWhere/OrWhere 扁平混用不按 SQL 优先级
expr = bolthold.Expr().
    Where("Country").Eq("CN").
    Or(bolthold.Group().And(
        bolthold.Column("Age").Lt(18),
        bolthold.Column("Name").Like("kid%"),
    ))

users := bolthold.Typed[User](store)
list, _ := users.FindExpr(expr)        // 或 store.FindExpr(&slice, expr)
```

`Column("F")` 支持 `Eq/Ne/Gt/Ge/Lt/Le/In/Between/Like/IsNull/Exists/NotExists/FindInSet`，
配合 `.Not()` 取反；`bolthold.Ref("OtherField")` 做字段间比较。

**数据驱动**（把来自配置/请求的条件数组转成查询，输入非法返回 error 而非 panic）：

```go
expr, err := bolthold.ExprFromConditions([]interface{}{
    []interface{}{"Country", "CN"},              // 省略操作符 = 等于
    []interface{}{"Age", ">=", 18},
    []interface{}{"Tags", "find_in_set", "vip"},
    []interface{}{"Name", "not like", "test%"},
})
// map 形态可带 "_logic": "or" 与 "conditions"/"items"
```

支持的操作符字符串、嵌套分组与 `_logic` 用法见 `references/api.md`。

## 泛型 TypedStore[T]（首选，类型安全）

`bolthold.Typed[T](store)` 覆盖底层能力，免去 `interface{}` 与手动类型断言：

```go
ts := bolthold.Typed[User](store)

// CRUD
_ = ts.Insert(1, u); _ = ts.Upsert(1, u); _ = ts.Update(1, u); _ = ts.Delete(1)
u, err := ts.Get(1)                    // 未命中 ErrNotFound
u, ok, err := ts.GetOK(1)              // 未命中 (零值, false, nil)，无需比对哨兵错误

// 查询 / 统计 / 聚合
list, _ := ts.Find(bolthold.Where("Age").Ge(18))
one, _  := ts.FindOne(bolthold.Where("Email").Eq(x))
n, _    := ts.Count(bolthold.Where("Age").Ge(18))
m, _    := ts.CountExpr(bolthold.Expr().Where("Age").Ge(18))
groups, _ := ts.FindAggregate(nil, "Country")

// 类型安全批量改删（回调直接拿 *T）
_ = ts.UpdateMatching(bolthold.Where("Age").Lt(18), func(u *User) error { u.Minor = true; return nil })
_ = ts.DeleteMatching(bolthold.Where("Disabled").Eq(true))
_ = ts.ForEach(nil, func(u *User) error { /* ... */ return nil })
```

**range-over-func 迭代器**（Go 1.23+，流式、省内存）：

```go
for u, err := range ts.All(bolthold.Where("Age").Ge(18)) {
    if err != nil { return err }
    // 使用 u；break 会安全终止底层游标
}
```

**类型安全事务**（多操作组合为一个原子事务，任一步失败整体回滚）：

```go
err := ts.Bolt().Update(func(tx *bolt.Tx) error {
    if err := ts.TxInsert(tx, order.ID, order); err != nil { return err }
    return ts.TxUpdateMatching(tx, bolthold.Where("ID").Eq(order.UserID), func(u *User) error {
        u.OrderCount++
        return nil
    })
})
```

事务内方法与非事务版一一对应：`TxInsert` `TxUpsert` `TxUpdate` `TxDelete` `TxGet`
`TxFind` `TxFindOne` `TxCount` `TxForEach` `TxUpdateMatching` `TxDeleteMatching`。
`ts.Store()` 逃生到底层 `*bolthold.Store`，`ts.Bolt()` 取底层 `*bolt.DB`。

## 聚合

```go
result, _ := store.FindAggregate(User{}, bolthold.Where("Age").Ge(18), "Country")
for _, grp := range result {
    var country string
    grp.Group(&country)
    fmt.Println(country, grp.Count(), grp.Avg("Age"), grp.Sum("Age"))
    var top User
    grp.Max("Age", &top)
}
```

`AggregateResult`：`Count()` `Sum(field)` `Avg(field)` `Min/Max(field, &dst)`
`Sort(field)` `Group(&dst...)` `Reduction(&slice)`。

## 索引与维护

- `boltholdIndex` / `boltholdUnique` / `boltholdSliceIndex` / `boltholdKey` 四种 tag。
- `store.ReIndex(User{}, nil)` 重建索引；`store.RemoveIndex(User{}, "Country")` 删除某索引。
- 查询用 `.Index("Name")` 强制走指定索引；未指定时按条件自动选择。

## 进一步阅读

- `references/api.md` — 完整操作符语义、`ExprFromConditions` 全部字符串操作符与嵌套/`_logic`
  规则、错误类型、事务与 bucket 变体清单、性能与并发注意事项。
