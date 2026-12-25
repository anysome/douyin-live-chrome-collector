# Store Subpackage Detail Reference

## Overview

The `store` subpackage (`cnb.cool/svn/kv/store`) wraps the KV data-plane client into a Redis-style key-value store with TTL (time-to-live), glob-pattern key listing, and a background sweeper for expired key cleanup.

## Key Encoding

Since KV keys must match `^[a-zA-Z0-9_]+$`, the store subpackage encodes logical keys into physical keys using hex encoding:

```
Logical key: "user:session:abc123"
Physical key: "namespace_myapp_a_user_session_abc123"
```

### Encoding Format

```
{namespace}_{appPrefix}_d_{hex_encoded_logical_key}
```

| Component | Source | Purpose |
|-----------|--------|---------|
| `namespace` | `WithNamespace()` option | Isolate different stores in the same KV binding |
| `appPrefix` | `WithAppPrefix()` option | Multi-app isolation |
| `d_` | literal prefix | Distinguishes store keys from RBAC keys |
| hex string | `hex.EncodeToString(key)` | Encodes arbitrary characters (including `:`, `-`, `.`, `/`) |

### Encoding Example

```go
store, _ := kvstore.New(client,
    kvstore.WithNamespace("authstore"),
    kvstore.WithAppPrefix("billing"),
)

store.Set(ctx, "session:abc-123", []byte("data"), time.Hour)
// Physical KV key: authstore_billing_d_73657373696f6e3a6162632d313233
```

**Important**: Logical keys can contain any characters including `:`, `-`, `.`, `/`. The hex encoding makes them KV-safe.

## TTL Simulation

EdgeOne KV does not support native TTL on keys. The store subpackage simulates TTL by storing an `expiresAt` metadata entry alongside each value.

### Storage Layout

For each logical key `k` with value `v` and TTL `t`, the store writes:

| Physical Key | Value | Purpose |
|-------------|-------|---------|
| `{prefix}_d_{hex(k)}` | `v` | The actual data |
| `{prefix}_t_{hex(k)}` | `{base64(expiresAt_bytes)}` | TTL metadata (Unix timestamp) |

When TTL is 0 (no expiry), the metadata key is not written.

### TTL Values

```go
store.TTL(ctx, "key")
// Returns:
//   -2 * time.Second  → key not found
//   -1 * time.Second  → key exists, no expiry
//   positive duration → remaining TTL
```

### SetKeepTTL

```go
store.SetKeepTTL(ctx, "key", []byte("new_value"))
// Updates the value but preserves the existing TTL.
// If no TTL was set, the key remains without expiry.
```

## Sweeper (Background Cleanup)

Since TTL is simulated, expired keys are not automatically deleted. The Sweeper periodically scans and removes expired entries.

### How It Works

1. Lists all keys matching the TTL metadata prefix (`{prefix}_t_*`)
2. Deserializes the `expiresAt` timestamp from each
3. Compares with current time
4. If expired: deletes both the data key and metadata key
5. Reports statistics

### SweepReport

```go
type SweepReport struct {
    Scanned        int       // Total keys scanned
    ExpiredDeleted int       // Keys deleted (both data + metadata)
    StartedAt      time.Time // Sweep start time
    FinishedAt     time.Time // Sweep end time
}

func (r SweepReport) Duration() time.Duration
```

### Configuration

```go
sweeper, _ := kvstore.NewSweeper(store,
    kvstore.WithSweepInterval(10*time.Minute), // Run interval (default: 10m)
    kvstore.WithSweepRunOnStart(true),          // Run immediately on start (default: true)
    kvstore.WithSweepLogger(logger),            // Custom logger (optional)
)
```

### Usage

```go
// Run blocks until context is cancelled
go sweeper.Run(ctx)

// Manual sweep (useful for testing or one-shot cleanup)
report, _ := sweeper.SweepNow(context.Background())
fmt.Printf("Cleaned %d expired keys in %v\n", report.ExpiredDeleted, report.Duration())
```

## Performance Considerations

### Keys() Glob Pattern Matching

`Keys(pattern)` uses KV's `List(prefix)` API under the hood. Since all store keys share the same prefix (`{namespace}_{appPrefix}_d_`), the store must:

1. List ALL store keys (pages of `WithListPageSize` entries)
2. Decode each hex key back to the logical key
3. Match against the glob pattern in Go

**Implication**: For stores with many keys, `Keys("*")` requires listing all keys. Use specific prefixes when possible: `Keys("user:*")` still scans all keys but filters faster.

### ListPageSize

```go
kvstore.WithListPageSize(200) // default
```

Larger page sizes reduce the number of KV round-trips but increase per-request memory. For stores with thousands of keys, increase to 500-1000.

### Write Amplification

Each `Set` with TTL writes two keys (data + metadata). Each `Delete` issues two delete commands. This is inherent to the simulated TTL approach.

## API Summary

| Method | Description | Error on not found? |
|--------|-------------|---------------------|
| `Get(key)` | Get value; returns `(nil, nil)` if not found | No |
| `Set(key, val, ttl)` | Set with TTL; `ttl=0` = no expiry | No |
| `Delete(key)` | Delete (idempotent) | No |
| `Exists(key)` | Check existence | No |
| `Keys(pattern)` | List keys matching glob | No |
| `Expire(key, ttl)` | Set/update TTL | No |
| `TTL(key)` | Get remaining TTL | No |
| `SetKeepTTL(key, val)` | Update value, keep TTL | No |
| `Clear()` | Delete all keys in namespace | No |
| `Ping()` | Health check | No |
| `Close()` | Close underlying client | No |
| `SweepExpired()` | One-shot expired key cleanup | No |

## Best Practices

1. **Always use `WithNamespace`** and `WithAppPrefix`** to avoid key collisions.
2. **Enable the Sweeper** in production — otherwise expired keys accumulate forever.
3. **Use `WithSweepInterval`** appropriate to your TTL scale — if TTLs are minutes, sweep every 5 minutes.
4. **Prefer `Get` over `Get + Exists`** — `Get` returns `(nil, nil)` for missing keys, no need for a separate existence check.
5. **Set `WithListPageSize`** based on expected key count: 200 for small stores, 1000 for large stores.
