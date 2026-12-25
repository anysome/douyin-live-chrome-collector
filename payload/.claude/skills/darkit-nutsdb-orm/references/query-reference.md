# Query Reference

## Overview

nutsdb-orm provides a generic, type-safe chain query builder. All queries start with `nutsorm.Query[T](db)` and return `*QueryBuilder[T]`, which supports method chaining.

## Query Conditions

### Comparison Operators

| Method | SQL Equivalent | Description |
|--------|---------------|-------------|
| `Eq(field, value)` | `field = value` | Equal |
| `Neq(field, value)` | `field != value` | Not equal |
| `Gt(field, value)` | `field > value` | Greater than |
| `Gte(field, value)` | `field >= value` | Greater or equal |
| `Lt(field, value)` | `field < value` | Less than |
| `Lte(field, value)` | `field <= value` | Less or equal |

```go
nutsorm.Query[User](db).Eq("Status", 1).Find()
nutsorm.Query[User](db).Gt("Age", 18).Find()
nutsorm.Query[User](db).Neq("Role", "guest").Find()
```

### Range Operators

| Method | SQL Equivalent | Description |
|--------|---------------|-------------|
| `Between(field, min, max)` | `field BETWEEN min AND max` | Inclusive range |
| `NotBetween(field, min, max)` | `field NOT BETWEEN min AND max` | Exclusive range |
| `In(field, values...)` | `field IN (values)` | In set |
| `NotIn(field, values...)` | `field NOT IN (values)` | Not in set |

```go
nutsorm.Query[User](db).Between("Age", 18, 65).Find()
nutsorm.Query[User](db).In("Status", 1, 2, 3).Find()
nutsorm.Query[User](db).NotIn("Role", "guest", "banned").Find()
```

### String Operators

| Method | Description |
|--------|-------------|
| `Like(field, prefix)` | Prefix match (field starts with value) |
| `NotLike(field, prefix)` | Negated prefix match |

```go
nutsorm.Query[User](db).Like("Name", "Admin").Find()     // Name starts with "Admin"
nutsorm.Query[User](db).NotLike("Name", "Test").Find()   // Name does NOT start with "Test"
```

**Note**: `Like` only supports **prefix matching**, not full regex or `%anywhere%` patterns. This is a performance decision — prefix matching can use B-tree indexes.

### Null Checks

| Method | Description |
|--------|-------------|
| `IsNull(field)` | Field is zero value or nil |
| `IsNotNull(field)` | Field is non-zero, non-nil |
| `NotNull(field)` | Alias for IsNotNull |

```go
nutsorm.Query[Article](db).IsNull("DeletedAt").Find()     // non-deleted
nutsorm.Query[User](db).IsNotNull("Email").Find()          // has email
```

## Compound Conditions (q package)

Import the `q` package for logical combinators:

```go
import "cnb.cool/svn/pkg/nutsdb-orm/q"
```

### Logical Operators

| Function | SQL | Description |
|----------|-----|-------------|
| `q.And(cond, ...)` | `cond1 AND cond2 AND ...` | All must match |
| `q.Or(cond, ...)` | `cond1 OR cond2 OR ...` | Any must match |
| `q.Not(cond)` | `NOT cond` | Negation |
| `q.True()` | `TRUE` | Always matches (identity) |

### Usage

```go
// AND: all conditions
users, _ := nutsorm.Query[User](db).
    Where(q.And(
        q.Eq("Status", 1),
        q.Gt("Age", 25),
    )).
    Find()

// OR: any condition
users, _ := nutsorm.Query[User](db).
    Where(q.Or(
        q.Eq("City", "Beijing"),
        q.Eq("City", "Shanghai"),
    )).
    Find()

// Nested AND/OR
users, _ := nutsorm.Query[User](db).
    Where(q.And(
        q.Eq("Status", 1),
        q.Or(
            q.Gt("Age", 50),
            q.Like("Name", "Admin"),
        ),
    )).
    Find()
// SQL equivalent: WHERE Status = 1 AND (Age > 50 OR Name LIKE 'Admin%')

// NOT
users, _ := nutsorm.Query[User](db).
    Where(q.Not(q.Eq("Status", 0))).
    Find()

// Dynamic query building with q.True()
conditions := q.True()
if statusFilter != 0 {
    conditions = q.And(conditions, q.Eq("Status", statusFilter))
}
if minAge > 0 {
    conditions = q.And(conditions, q.Gt("Age", minAge))
}
users, _ := nutsorm.Query[User](db).Where(conditions).Find()
```

**Important**: `Where()` with compound conditions triggers a full scan — all conditions are evaluated in Go after reading records. Only single `Eq()` conditions on indexed fields can use index lookups.

## Pagination

### Paginate

```go
result, err := nutsorm.Query[User](db).
    Eq("Status", 1).
    Paginate(pageNum, pageSize) // 1-indexed page number
```

**Result type**:
```go
type PaginateResult[T any] struct {
    Data       []T
    Total      int
    TotalPages int
    HasMore    bool
}
```

### Skip/Limit

```go
users, _ := nutsorm.Query[User](db).
    Skip(50).
    Limit(10).
    Find()
```

### Page (alias)

```go
users, _ := nutsorm.Query[User](db).Page(2, 20).Find() // returns []T only
```

## Iteration

### Iterator (Go 1.25+)

```go
for user, err := range nutsorm.Query[User](db).Eq("Status", 1).Iter() {
    if err != nil {
        break
    }
    fmt.Println(user.Name)
}
```

Uses `iter.Seq2[T, error]` — memory-efficient for large result sets.

### Chunk Processing

```go
err := nutsorm.Query[User](db).Eq("Status", 1).Chunk(100, func(users []User) bool {
    for _, u := range users {
        process(u)
    }
    return true  // true = continue, false = stop
})
```

## Advanced Methods

### Order

```go
nutsorm.Query[User](db).Reverse().Find() // reverse order (default is ascending by ID)
```

### Clone/Reset

```go
base := nutsorm.Query[User](db).Eq("Status", 1)
clone := base.Clone() // independent copy for reuse
```

### FindOrEmpty / FindOrFail

```go
users, _ := nutsorm.Query[User](db).Eq("Age", 999).FindOrEmpty() // []T, nil
users, _ := nutsorm.Query[User](db).Eq("Age", 999).FindOrFail()   // error if empty
```

### Random Sampling

```go
users, _ := nutsorm.Query[User](db).Eq("Status", 1).Random(5) // 5 random records
```

### FirstOrCreate / UpdateOrCreate

```go
// Create if not exists, return existing if exists
user, created, _ := nutsorm.Query[User](db).
    Eq("Email", "test@example.com").
    FirstOrCreate(&User{Email: "test@example.com", Name: "New"})

// Update if exists, create if not
user, created, _ = nutsorm.Query[User](db).
    Eq("Email", "test@example.com").
    UpdateOrCreate(
        &User{Email: "test@example.com"},
        func(existing *User) {
            existing.LoginCount++ // modify existing
        },
    )
```

### Delete by Query

```go
deleted, _ := nutsorm.Query[User](db).
    Eq("IsActive", false).
    Delete()
// Returns number of deleted records
```

## Soft Delete Filtering

For models with `nutsorm.FullModel` (includes `DeletedAt`):

```go
// Default: exclude soft-deleted records
users, _ := nutsorm.Query[Article](db).Find()

// Include soft-deleted records
users, _ := nutsorm.Query[Article](db).WithTrashed().Find()

// Only soft-deleted records
users, _ := nutsorm.Query[Article](db).OnlyTrashed().Find()
```

## Field Extraction

```go
// Single value from first matching record
email, _ := nutsorm.ValueAs[string](qb, "Email")

// One field from all matching records
names, _ := nutsorm.Pluck[string](nutsorm.Query[User](db).Eq("Status", 1), "Name")

// Unique values of one field
ages, _ := nutsorm.PluckUnique[int](nutsorm.Query[User](db), "Age")
```

## Transaction Queries

Queries work inside transactions and see uncommitted writes:

```go
tx, _ := db.Begin(true)
defer func() { _ = tx.Rollback() }()

tx.Save(&User{Email: "test@example.com", Name: "Test"})

// This query sees the uncommitted save
users, _ := nutsorm.Query[User](tx).Eq("Email", "test@example.com").Find()

tx.Commit()
```

## Performance Notes

1. **Single `Eq()` on indexed field** → O(1) index lookup (fastest)
2. **Compound conditions** → Full scan with Go-side filtering
3. **Always use `Limit()`** on large tables to avoid OOM
4. **Use `Chunk()` or `Iter()`** instead of `Find()` for large datasets
5. **`Count()` does a full scan** — no index-based counting
6. **`Paginate()` scans all records** to compute Total/TotalPages — use `Skip/Limit` for pure offset-based queries
