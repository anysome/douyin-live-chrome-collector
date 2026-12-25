# RBAC Subpackage Detail Reference

## Overview

The `rbac` subpackage (`cnb.cool/svn/kv/rbac`) implements a complete Role-Based Access Control system built on top of the KV data-plane client's `List(prefix)` capability. It stores users, roles, permissions, and their many-to-many relationships using key-value pairs.

## Key Encoding

RBAC uses Base32-no-padding encoding for IDs and permissions to create KV-safe keys.

### Encoding Scheme

| Entity | Physical Key Format | Example |
|--------|--------------------|---------|
| User | `{ns}_{prefix}_u_{base32(userID)}` | `rbac_myapp_u_K4R4XIZD` |
| Role | `{ns}_{prefix}_r_{base32(roleID)}` | `rbac_myapp_r_K5T4XIZE` |
| User→Role | `{ns}_{prefix}_ur_{base32(userID)}_{base32(roleID)}` | `rbac_myapp_ur_K4R4XIZD_K5T4XIZE` |
| Role→User | `{ns}_{prefix}_ru_{base32(roleID)}_{base32(userID)}` | `rbac_myapp_ru_K5T4XIZE_K4R4XIZD` |
| Role→Permission | `{ns}_{prefix}_rp_{base32(roleID)}_{base32(permission)}` | `rbac_myapp_rp_K5T4XIZE_MFRGGZDF` |

**Why Base32?** More compact than hex (5 bits per char vs 4), no ambiguous characters, case-insensitive, all characters are KV-safe (`^[a-zA-Z0-9_]+$`).

### Dual-Direction Indexes

User↔Role relationships are stored in both directions to support efficient queries in both directions:

```go
// Forward: user → roles (list by role prefix for user)
mgr.GetRolesForUser(ctx, "user_001")
// Scans: ur_{base32("user_001")}_*

// Reverse: role → users (list by role prefix)
mgr.GetUsersForRole(ctx, "role_admin")
// Scans: ru_{base32("role_admin")}_*
```

This means:
- `AssignRole` writes TWO keys (ur_ and ru_)
- `RevokeRole` deletes TWO keys
- `DeleteUser` cascades: deletes user + all ur_ entries
- `DeleteRole` cascades: deletes role + all rp_ entries + all ru_ entries

## Permission String Format

Permissions use a dot-separated hierarchical format:

```
resource.action
```

Examples:
- `article.read` — Read articles
- `article.write` — Write articles
- `article.delete` — Delete articles
- `user.*` — All user actions (wildcard)
- `*` — All actions on all resources (superuser)

### Wildcard Matching

When `CheckPermission(ctx, userID, "article.read")` is called, the RBAC system checks in this order:

1. **Exact match**: Does any role have `"article.read"`?
2. **Wildcard fallback**: Does any role have `"article.*"`?
3. **Super wildcard**: Does any role have `"*"`?

This means granting `"article.*"` automatically grants `"article.read"`, `"article.write"`, etc.

## Decision Cache

When `WithDecisionCacheTTL` is enabled, `CheckPermission` results are cached in-process to avoid KV round-trips on every auth check.

### How It Works

```go
mgr, _ := rbac.New(client,
    rbac.WithDecisionCacheTTL(5*time.Second),
)

// First call: checks KV (slow)
ok, _ := mgr.CheckPermission(ctx, "user_001", "article.read")

// Subsequent calls within 5s: cached (fast, no KV call)
ok, _ := mgr.CheckPermission(ctx, "user_001", "article.read")
```

### Cache Key

The cache key is `{userID}:{permission}`. This means:
- Same user, same permission → cache hit
- Same user, different permission → cache miss
- Different user, same permission → cache miss

### Cache Invalidation

The cache is automatically invalidated when:
- `GrantPermission` is called for any role
- `RevokePermission` is called for any role
- `AssignRole` is called for any user
- `RevokeRole` is called for any user
- The TTL expires naturally

**Manual invalidation** (useful when external systems modify RBAC data):

```go
adapter.InvalidateAuthorization(ctx, "user_001")
```

This clears all cached decisions for the specified user.

### When to Use Cache

| Scenario | Cache TTL | Reason |
|----------|-----------|--------|
| High-frequency API auth | `5s` | 5 requests/second per user |
| Admin dashboards | `30s` | Occasional permission checks |
| Batch processing | disabled | Low frequency, prefer consistency |

## AuthAdapter

The `AuthAdapter` bridges RBAC to authentication frameworks that expect `PermissionLoader` and `RoleLoader` interfaces.

### UserID Resolution

Many auth frameworks use a "login ID" (username, email, OAuth subject) that differs from the RBAC internal user ID. The AuthAdapter handles this mapping:

```go
adapter, _ := rbac.NewAuthAdapter(mgr,
    rbac.WithAuthUserIDResolver(func(loginID string) (string, error) {
        // "alice" → "user_001"
        return lookupUserID(loginID), nil
    }),
    rbac.WithAuthLoginIDResolver(func(userID string) (string, error) {
        // "user_001" → "alice"
        return lookupLoginID(userID), nil
    }),
)
```

### Auto-Create

When `WithAuthAutoCreateUser(true)` is set, the adapter automatically creates an RBAC user entry if one doesn't exist when checking permissions. This is useful for "just-in-time" provisioning:

```go
adapter, _ := rbac.NewAuthAdapter(mgr,
    rbac.WithAuthAutoCreateUser(true),
)

// First time "alice" logs in → auto-creates user
adapter.HasPermission(ctx, "alice", "article.read")
```

## Performance Characteristics

| Operation | KV Calls | Latency |
|-----------|----------|---------|
| `CheckPermission` (cached) | 0 | ~0.1µs (in-memory) |
| `CheckPermission` (uncached) | 2-3 | ~5ms |
| `GetRolesForUser` | 1-2 | ~3ms |
| `GetPermissionsForRole` | 1-2 | ~3ms |
| `AssignRole` | 2 writes | ~5ms |
| `CreateUser` | 1 write | ~2ms |
| `CreateRole` | 1 write | ~2ms |

## Best Practices

1. **Use hierarchical permission names** (`resource.action`) for wildcard support.
2. **Enable decision cache** for any user-facing API with frequent auth checks.
3. **Use `AuthAdapter`** instead of calling `Manager` directly in HTTP handlers.
4. **Set `WithNamespace` and `WithAppPrefix`** matching your store configuration if both are used.
5. **Implement `UserIDResolver`** if your auth system uses different identifiers.
6. **Keep permission names short** — Base32 encoding amplifies length, and KV has a 512-byte key limit.
7. **Cascade deletes are automatic** — `DeleteUser` removes all user-role relationships; `DeleteRole` removes all role-permission and user-role relationships.
