# Indexing Guide

## Overview

nutsdb-orm supports two types of indexes that dramatically improve query performance by avoiding full scans:

| Index Type | Tag | Lookup Speed | Constraint |
|-----------|-----|-------------|------------|
| Unique | `nutsorm:"unique"` | ~3µs | Max 1 record per value |
| Non-Unique | `nutsorm:"index"` | ~3µs | Many records per value |

**Performance comparison**: Unique index lookup: **3µs** vs Full scan: **2.5ms** (833x faster for large datasets).

## Unique Index

A unique index enforces a one-to-one mapping between a field value and a record.

```go
type User struct {
    ID    int    `nutsorm:"id,increment"`
    Email string `nutsorm:"unique"` // only one user per email
    Name  string
}
```

**Behavior**:
- `Save()` with duplicate unique value → returns `ErrAlreadyExists`
- `Update()` with changed unique field → auto-updates index (old → new)
- `Delete()` → auto-removes index entry
- Lookup: `db.One("Email", "alice@example.com", &user)` → direct index lookup

**Use cases**:
- Email addresses, usernames, API keys
- Any field that must be unique per record

## Non-Unique Index

A non-unique index maps one field value to many records.

```go
type Article struct {
    ID       int    `nutsorm:"id,increment"`
    Title    string `nutsorm:"unique"`
    AuthorID int    `nutsorm:"index"`  // many articles per author
    Status   int    `nutsorm:"index"`  // many articles per status
}
```

**Behavior**:
- `Save()` → adds index entry (no uniqueness check)
- `Update()` with changed indexed field → auto-updates index
- `Delete()` → auto-removes index entry
- Query: `nutsorm.Query[Article](db).Eq("AuthorID", 42).Find()` → uses index

**Use cases**:
- Foreign keys, status fields, category fields
- Any field frequently used in WHERE clauses

## How Indexes Work Internally

### Index Storage

Each index is stored as a separate NutsDB bucket:

```
Bucket: user_email_idx
  Key: "alice@example.com" → Value: user's primary key (ID)

Bucket: article_authorid_idx
  Key: "42" → Value: []int{1, 5, 12, 27}  // all IDs for AuthorID=42
```

### Record Envelope

Records with indexed fields use a **record envelope** — the indexed field values are stored separately alongside the record body. This enables fast index lookups without deserializing the full record.

```
Bucket: users
  Key: 1 → {ID:1, Email:"alice@...", Name:"Alice", ...}  // full record

Bucket: users_email_idx
  Key: "alice@example.com" → 1  // index entry
```

### Auto-Maintenance

Indexes are automatically maintained on all write operations:

| Operation | Index Maintenance |
|-----------|------------------|
| `Save` | Insert all index entries; check unique constraints |
| `Update` | Delete old index entries + insert new ones |
| `Delete` | Delete all index entries |
| `SoftDelete` | No index change (record still accessible with `WithTrashed`) |

## Index and Query Interaction

### When Indexes Are Used

```go
// ✅ Uses unique index — O(1) lookup
db.One("Email", "alice@example.com", &user)

// ✅ Uses non-unique index — O(1) lookup + O(n) scan where n = matches
nutsorm.Query[Article](db).Eq("AuthorID", 42).Find()

// ✅ Single indexed condition uses the index
nutsorm.Query[Article](db).Eq("Status", 1).Find()

// ❌ Multiple conditions — falls back to full scan
nutsorm.Query[User](db).Eq("Status", 1).Gt("Age", 25).Find()
// Even if "Status" is indexed, "Age" is not → full scan with Status filter applied

// ❌ Unindexed field → full scan
nutsorm.Query[User](db).Eq("Name", "Alice").Find()
// "Name" has `nutsorm:"index"` → uses index ✅

// ❌ Full scan — no indexed condition
nutsorm.Query[User](db).Gt("Age", 25).Find()
// "Age" is not indexed → scans all records
```

### Query Optimization Rules

1. **Single `Eq()` on indexed field** → uses index directly (fastest)
2. **Single `Eq()` on unique field** → direct lookup (fastest possible)
3. **Multiple conditions** → falls back to full scan, applies all filters
4. **`Like()`, `Between()`, `In()`** on indexed field → index lookup, then filter
5. **No indexed condition** → full scan

### Performance Comparison

| Query Pattern | 10K records | 100K records |
|--------------|-------------|--------------|
| `One("Email", ...)` (unique index) | ~3µs | ~3µs |
| `Eq("Status", 1)` (non-unique, 50% match) | ~5µs + scan | ~5µs + scan |
| `Gt("Age", 25)` (no index) | ~2.5ms | ~25ms |
| `Eq("Status", 1).Gt("Age", 25)` | ~2.5ms | ~25ms |
| `Count` (full scan) | ~1ms | ~10ms |

## Best Practices

1. **Index all frequently queried fields** — the overhead is minimal.
2. **Use `unique` for natural keys** — email, username, slug, API key.
3. **Use `index` for foreign keys and status fields** — AuthorID, Status, Type.
4. **Avoid indexing rarely-queried fields** — each index adds write overhead.
5. **For compound queries, index the most selective field** — if you query `Status + Age`, index whichever has fewer distinct values.
6. **Monitor index size** — non-unique indexes store lists of IDs per value. Very high cardinality fields (like timestamps) create large index entries.
7. **Use `Chunk()` or `Iter()` for large result sets** — even indexed queries can return thousands of records.

## Index Limitations

1. **No compound indexes** — can't create an index on (Status, Age) together.
2. **No partial indexes** — can't index records where Status = 1 only.
3. **Index updates are O(1)** per index per save/update/delete.
4. **Non-unique indexes store all matching IDs** — for very common values (e.g., Status=1 on 90% of records), the index entry grows large.
5. **No index-only scans** — even index lookups read the full record body.
