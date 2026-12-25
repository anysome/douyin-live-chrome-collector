---
name: darkit-nutsdb-orm
description: "Generic-first Go ORM framework for NutsDB with compile-time type safety, auto-index maintenance, chain query builder (Laravel/ThinkPHP style), soft delete, timestamps, transactions, iter.Seq2 iterators, and five data structures (BTree KV, List, Set, ZSet, TimeSeries). Use this skill whenever building Go applications that use nutsdb-orm, defining models with struct tags, performing CRUD via QueryBuilder[T], or using List/Set/ZSet/TimeSeries data structures."
license: MIT
user-invocable: true
disable-model-invocation: false
---

# nutsdb-orm (nutsorm)

## What is nutsorm?

A generic-first ORM framework for [NutsDB](https://github.com/nutsdb/nutsdb) (Go 1.25+) providing compile-time type-safe data access, automatic index maintenance (unique + non-unique), chain query builder, soft delete, auto timestamps, transactions, and five data structures (BTree KV, List, Set, ZSet, TimeSeries). Unique index queries achieve 3µs latency.

## Import Path

```
cnb.cool/svn/pkg/nutsdb-orm
```

Install: `go get cnb.cool/svn/pkg/nutsdb-orm@latest`

## Core API Reference

### Opening & Initializing

```go
import "cnb.cool/svn/pkg/nutsdb-orm"

// Open database (default JSON codec)
db, err := nutsorm.Open("/data/kvdb")
// Open with options
db, err := nutsorm.Open("/data/kvdb", nutsorm.WithHighPerformance())
defer db.Close()

// Initialize model (creates bucket + index buckets)
db.Init(&User{})
```

### Model Definition (Struct Tags)

```go
type User struct {
    nutsorm.TimestampModel                    // auto CreatedAt/UpdatedAt
    ID    int    `nutsorm:"id,increment"`     // auto-increment PK
    Email string `nutsorm:"unique"`           // unique index
    Name  string `nutsorm:"index"`            // non-unique index
    Age   int                                // no index
}

// Full model (timestamps + soft delete)
type Article struct {
    nutsorm.FullModel                         // CreatedAt + UpdatedAt + DeletedAt
    ID    int    `nutsorm:"id,increment"`
    Title string `nutsorm:"unique"`
}
```

Tags: `id` (primary key), `increment` (auto-increment, int only), `unique`, `index`, `bucket:name` (custom bucket), `omitempty`

### CRUD Operations

```go
// Save (auto-fills ID, sets timestamps)
user := &User{Email: "alice@example.com", Name: "Alice"}
db.Save(user)

// Update (auto-handles index changes)
user.Name = "Bob"
db.Update(user)

// Partial update
db.UpdateFields(user, "Name", "Age")

// Upsert (insert if not exists, update if exists)
db.Upsert(user)

// Delete
db.Delete(user)
db.DeleteByID(&User{}, 1)
db.DeleteByIDs(&User{}, []int{1, 2, 3})

// Batch
db.SaveAll([]*User{&u1, &u2})
db.UpdateAll([]*User{&u1, &u2})
db.UpsertAll([]*User{&u1, &u2})
```

### Non-Generic Queries (Node interface)

```go
var user User
db.One("Email", "alice@example.com", &user)  // by index field
db.FindByID(1, &user)                        // by primary key

var users []User
db.All(&users)
db.FindByIDs([]int{1,2,3}, &users)

exists, _ := db.Exists("Email", "alice@example.com", &User{})
count, _ := db.Count(&User{})
```

### Generic Chain Query Builder

```go
// Query[T] returns *QueryBuilder[T]
users, err := nutsorm.Query[User](db).
    Eq("Status", 1).
    Gt("Age", 18).
    Limit(10).
    Find()

user, err := nutsorm.Query[User](db).
    Eq("Email", "alice@example.com").
    First()

count, err := nutsorm.Query[User](db).
    Eq("Status", 1).
    Count()

deleted, err := nutsorm.Query[User](db).
    Lt("Age", 18).
    Delete()
```

#### Query Conditions

```go
// Comparison
Eq("Status", 1)              // equal
Neq("Status", 0)             // not equal
Gt("Age", 18)                // greater than
Gte("Age", 18)               // greater or equal
Lt("Age", 60)                // less than
Lte("Age", 60)               // less or equal

// Range
Between("Age", 18, 60)       // inclusive range
NotBetween("Age", 0, 17)     // exclusive range
In("Status", 1, 2, 3)        // in set
NotIn("Status", 0, -1)       // not in set

// String
Like("Name", "Admin")        // prefix match (string fields only)
NotLike("Name", "Test")

// Null
IsNull("DeletedAt")          // zero value or nil
IsNotNull("Email")           // non-zero, non-nil
```

#### Compound Conditions (q package)

```go
import "cnb.cool/svn/pkg/nutsdb-orm/q"

users, _ := nutsorm.Query[User](db).
    Where(q.And(
        q.Eq("Status", 1),
        q.Or(q.Gt("Age", 30), q.Like("Name", "Admin")),
    )).
    Find()
```

#### Pagination, Iteration & Advanced

```go
// Pagination
result, _ := nutsorm.Query[User](db).
    Eq("Status", 1).
    Paginate(1, 20)
// result.Data, result.Total, result.TotalPages, result.HasMore

// Iterator (Go 1.25+)
for user, err := range nutsorm.Query[User](db).Eq("Status", 1).Iter() {
    if err != nil { break }
    fmt.Println(user.Name)
}

// Chunk processing
nutsorm.Query[User](db).Chunk(100, func(users []User) bool {
    process(users)
    return true  // false to stop
})

// Skip/Limit/Reverse/Page
nutsorm.Query[User](db).Skip(10).Limit(5).Find()
nutsorm.Query[User](db).Reverse().Find()
nutsorm.Query[User](db).Page(2, 20).Find()

// Clone/Reset
clone := nutsorm.Query[User](db).Eq("Status", 1).Clone()

// FindOrEmpty / FindOrFail
users, _ := nutsorm.Query[User](db).FindOrEmpty()
users, _ := nutsorm.Query[User](db).FindOrFail()

// Random sampling
users, _ := nutsorm.Query[User](db).Random(5)

// FirstOrCreate / UpdateOrCreate
user, created, _ := nutsorm.Query[User](db).
    Eq("Email", "test@example.com").
    FirstOrCreate(&User{Email: "test@example.com", Name: "New"})

user, created, _ := nutsorm.Query[User](db).
    Eq("Email", "test@example.com").
    UpdateOrCreate(&User{Email: "test@example.com"}, func(existing *User) {
        existing.LoginCount++
    })
```

#### Field Extraction

```go
email, _ := nutsorm.ValueAs[string](qb, "Email")
names, _ := nutsorm.Pluck[string](nutsorm.Query[User](db), "Name")
uniqueAges, _ := nutsorm.PluckUnique[int](nutsorm.Query[User](db), "Age")
```

### Soft Delete

```go
db.SoftDelete(&article)          // set DeletedAt = now
db.SoftDeleteByID(&Article{}, 1) // by ID
db.Restore(&article)             // clear DeletedAt
db.RestoreByID(&Article{}, 1)
db.ForceDelete(&article)         // physical delete

// Query filtering
nutsorm.Query[Article](db).Find()            // exclude deleted
nutsorm.Query[Article](db).WithTrashed().Find()  // include deleted
nutsorm.Query[Article](db).OnlyTrashed().Find() // only deleted
```

### Transactions

```go
tx, err := db.Begin(true)  // true = writable
defer func() { _ = tx.Rollback() }()
tx.Save(&user1)
tx.Save(&user2)
users, _ := nutsorm.Query[User](tx).Eq("Status", 1).Find()
tx.Commit()
```

### Raw KV API

```go
raw := db.Bucket("cache").Raw()
raw.Put([]byte("key"), []byte("value"), 0)          // TTL=0 = no expiry
raw.Put([]byte("temp"), []byte("data"), 3600)       // 1h TTL
val, _ := raw.Get([]byte("key"))
raw.Delete([]byte("key"))
vals, _ := raw.RangeScan([]byte("a"), []byte("z"))
vals, _ := raw.PrefixScan([]byte("prefix"), 0, 100)
// Key limit: 4KB, Value limit: 16MB
```

### Bucket & Codec (Immutable Pattern)

```go
// Switch bucket (returns new Node)
tenantDB := db.Bucket("tenant:123")
// Use different codec
msgpackDB := db.WithCodec(msgpack.Codec)
```

## Subpackages

### `cnb.cool/svn/pkg/nutsdb-orm/ds` — Data Structures

```go
// List[T] - bounded/unbounded list
list := nutsorm.List[Task](db, "queue")
list.Push(Task{Name: "job1"})        // append
list.LPush(Task{Name: "job0"})       // prepend
task, _ := list.Pop()                // pop tail
task, _ := list.LPop()               // pop head
task, _ := list.LPeek()              // peek head (no remove)
task, _ := list.RPeek()              // peek tail (no remove)
tasks, _ := list.Range(0, 9)         // slice
count, _ := list.Len()
list.LRem(1, task)                   // remove by value
list.LTrim(0, 99)                    // trim to range
list.LRemByIndex(2, 5)               // remove by index
for t, err := range list.Iter() {}   // iterate all
for t, err := range list.IterRange(0, 9) {} // range iterate
// Bounded queue
queue := nutsorm.List[Task](db, "jobs").WithMaxSize(1000)
stack := nutsorm.List[Task](db, "jobs").WithMaxSize(100, ds.EvictNewest)

// Set[T] - set with union/intersection/difference
tags := nutsorm.Set[string](db, "tags")
tags.Add("go", "rust")
tags.Remove("python")
exists, _ := tags.Contains("go")
members, _ := tags.Members()
count, _ := tags.Card()
popped, _ := tags.Pop()                     // random pop
random, _ := tags.RandomMembers(5)           // random sample (no delete)
union, _ := tags1.Union(tags2)               // same bucket only
inter, _ := tags1.Intersection(tags2)        // in-memory
diff, _ := tags1.Difference(tags2)

// ZSet[T] - sorted set with score ordering
leaderboard := nutsorm.ZSet[Player](db, "scores")
leaderboard.Add(100.5, Player{Name: "Alice"})
top10, _ := leaderboard.RangeByRank(0, 10)
top3, _ := leaderboard.RangeByRankWithScores(0, 3) // []ScoredMember[T]
rank, _ := leaderboard.Rank(player)
revRank, _ := leaderboard.ZRevRank(player)
score, _ := leaderboard.ZScore(player)
count, _ := leaderboard.ZCard()
leaderboard.ZRem(player)
leaderboard.IncrBy(5.0, player)                    // increment score
leaderboard.RemRangeByScore(0, 50)                 // delete by score range
zcount, _ := leaderboard.ZCount(0, 100)            // count in score range
for v, err := range leaderboard.Iter() {}
for v, err := range leaderboard.IterRangeByRank(0, 10) {}
// Bounded top-N leaderboard
lb := nutsorm.ZSet[Player](db, "scores").WithMaxSize(100)
```

### `cnb.cool/svn/pkg/nutsdb-orm/ts` — Time Series

```go
// TimeSeries[T] - numeric types only, binary encoding (5x faster than JSON)
metrics := nutsorm.TimeSeries[float64](db, "cpu_usage").
    WithRetention(24 * time.Hour).
    WithMaxPoints(10000)

metrics.Write(75.5)                                // auto timestamp
metrics.WriteAt(time.Now(), 80.0)                  // explicit time
metrics.WriteBatch([]ts.Point[float64]{...})        // batch write

// Queries return *Query[T]
points, _ := metrics.Range(start, end).Find()
points, _ := metrics.Last(time.Hour).Find()
points, _ := metrics.LastN(100).Find()
points, _ := metrics.FirstN(10).Find()
points, _ := metrics.All().Find()
count, _ := metrics.Last(time.Hour).Count()
values, _ := metrics.Last(time.Hour).Values()
latest, _ := metrics.Latest()
oldest, _ := metrics.Oldest()

// Aggregation (package-level or query method)
sum, _ := ts.Sum(metrics.Last(time.Hour))
avg, _ := ts.Avg(metrics.Last(time.Hour))           // or metrics.Last(time.Hour).Avg()
min, _ := ts.Min(metrics.Last(time.Hour))
max, _ := ts.Max(metrics.Last(time.Hour))
stats, _ := ts.Statistics(metrics.All())            // Count, Sum, Avg, Min, Max

metrics.Clear()
metrics.Trim(start, end)

// TimeSeriesAny[T] - any type, MsgPack encoded
type Metric struct { Value float64; Host string }
m := nutsorm.TimeSeriesAny[Metric](db, "metrics").WithRetention(24*time.Hour)
m.Write(Metric{Value: 75.5, Host: "s1"})
pts, _ := m.Last(time.Hour).Find()   // []PointAny[Metric]
m.Count(), m.Latest(), m.Oldest(), m.Clear(), m.Trim(start, end)
```

### `cnb.cool/svn/pkg/nutsdb-orm/q` — Query Matchers

Logical combinators: `q.And(...)`, `q.Or(...)`, `q.Not(...)`, `q.True()`
Comparison: `q.Eq`, `q.Neq`, `q.Gt`, `q.Lt`, `q.Gte`, `q.Lte`
Advanced: `q.Like`, `q.NotLike`, `q.Between`, `q.NotBetween`, `q.In`, `q.NotIn`, `q.IsNull`, `q.IsNotNull`, `q.NotNull`

### `cnb.cool/svn/pkg/nutsdb-orm/codec` — Codec Interface

```go
type MarshalUnmarshaler interface {
    Marshal(v any) ([]byte, error)
    Unmarshal(b []byte, v any) error
    Name() string
}
```

Implementations:
- `cnb.cool/svn/pkg/nutsdb-orm/codec/json` → `json.Codec` (default)
- `cnb.cool/svn/pkg/nutsdb-orm/codec/msgpack` → `msgpack.Codec` (recommended for production)
- `cnb.cool/svn/pkg/nutsdb-orm/codec/gob` → `gob.Codec`

## Configuration Reference

```go
// Preset configurations
nutsorm.WithHighPerformance()       // Hint+MergeV2+Cache10K+Buffer16MB
nutsorm.WithSingleNodeProduction()  // above + SyncWrite+MergeInterval1h

// Individual options
nutsorm.WithCodec(c)                // set codec (default: json.Codec)
nutsorm.WithRootBucket("prefix")    // namespace isolation
nutsorm.WithHintFile(true)          // ~90% faster restart
nutsorm.WithMergeV2(true)           // enable MergeV2
nutsorm.WithCacheSize(n)            // LRU cache entries (0=off)
nutsorm.WithSyncWrite(bool)         // sync writes (default true)
nutsorm.WithCommitBuffer(bytes)     // write buffer (default 4MB)
nutsorm.WithAutoMerge(d)            // auto merge interval (default 2h, 0=off)
nutsorm.WithOptions(nutsOpts)       // pass raw NutsDB options
```

### Ensure Functions (required before tx usage of DS)

```go
nutsorm.EnsureList(db, "queue")         // must call before Begin
nutsorm.EnsureSet(db, "tags")
nutsorm.EnsureZSet(db, "scores")
nutsorm.EnsureTimeSeries(db, "metrics")
```

## Error Handling

Key sentinel errors (all in `nutsorm` package):

| Error | Meaning |
|---|---|
| `ErrNotFound` | Record not found |
| `ErrAlreadyExists` | Unique index conflict |
| `ErrZeroID` | Primary key is zero value |
| `ErrStructPtrNeeded` | Expected *struct |
| `ErrSlicePtrNeeded` | Expected *slice or slice |
| `ErrInvalidLimit` | Limit < -1 |
| `ErrInvalidSkip` | Skip < 0 |
| `ErrInvalidChunkSize` | Chunk size <= 0 |
| `ErrFieldNotFound` | Field name not found |
| `ErrTypeMismatch` | Type assertion failed (ValueAs/ColumnAs) |
| `ErrKeyTooLarge` | Key > 4KB |
| `ErrValueTooLarge` | Value > 16MB |
| `ErrDataStructureBucketNotInitialized` | Must call Ensure* before tx usage |
| `ErrTransactionClosed` | Commit/Rollback called twice |
| `ErrNestedTransactionNotSupported` | No nested tx |
| `ErrBucketNotFound` | Bucket does not exist |

Check with `errors.Is(err, nutsorm.ErrNotFound)`.

## Best Practices

1. **Always index high-frequency query fields.** Unique index: 3µs vs full scan: 2.5ms (833x). Multi-condition queries (e.g., `Eq + Gt`) cannot use index and fall back to full scan.

2. **Use batch operations.** `db.SaveAll(users)` in a single transaction beats individual `db.Save` calls.

3. **Use Chunk/Iter for large datasets** to avoid OOM. Never call `Find()` without limit on large tables.

4. **Embed model base structs** for automatic timestamps/soft-delete:
   - `nutsorm.TimestampModel` → CreatedAt + UpdatedAt
   - `nutsorm.FullModel` → CreatedAt + UpdatedAt + DeletedAt

5. **Use MsgPack codec in production** (`msgpack.Codec`) for better performance. JSON is default for readability.

6. **Call `defer func() { _ = tx.Rollback() }()`** after `Begin`. Commit/Rollback are not idempotent.

7. **Call Ensure* functions before `Begin`** when using List/Set/ZSet/TimeSeries inside transactions.

8. **Records with indexed fields use record envelope** (binary projection stored alongside body). This means old-format records are auto-upgraded on next write. No manual migration needed.

9. **`db.Close()` is not idempotent** — call exactly once before process exit.

## Bundled Resources

The following resource files are available. Read them when the task matches the described scenario.

### Code Templates (assets/)
- `assets/model-definition.go.tmpl` — Use when defining ORM models with struct tags: primary keys (increment), unique/non-unique indexes, custom buckets, omitempty, TimestampModel, FullModel, and embedded models.
- `assets/crud-operations.go.tmpl` — Use when implementing basic CRUD: Save/SaveAll, Update/UpdateFields/UpdateAll, Upsert, Delete/DeleteByID/DeleteByIDs, FindByID/One/All/Exists/Count, and error handling.
- `assets/query-builder.go.tmpl` — Use when building complex queries with comparison operators, compound conditions (q.And/q.Or/q.Not), pagination (Paginate/Skip/Limit), iteration (Iter/Chunk), field extraction (Pluck/ValueAs), and dynamic query building.
- `assets/data-structures.go.tmpl` — Use when working with List/Set/ZSet data structures: bounded queues, stacks, unique collections, set operations (union/intersection/difference), sorted leaderboards, and bounded top-N.
- `assets/timeseries.go.tmpl` — Use when storing and querying time-series numeric data: Write/WriteAt/WriteBatch, Range/Last/LastN queries, aggregation (Sum/Avg/Min/Max/Statistics), retention, and TimeSeriesAny for struct types.
- `assets/transaction.go.tmpl` — Use when using transactions: Begin/Commit/Rollback pattern, batch operations, rollback safety, queries inside transactions, and data structures in transactions (with Ensure* prerequisite).

### Reference Documentation (references/)
- `references/indexing-guide.md` — Read when the user asks about index types, index performance, query optimization, when indexes are used vs full scan, or index internals.
- `references/query-reference.md` — Read when the user needs a complete reference of all query conditions, compound conditions, pagination methods, iteration, soft delete filtering, or field extraction.
