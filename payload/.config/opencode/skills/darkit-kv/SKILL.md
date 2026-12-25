---
name: darkit-kv
description: "Production-grade Go SDK for EdgeOne Pages KV storage, providing a complete control-plane (API binding fetch + AES-256-CBC decryption) and data-plane (RESP/TCP protocol) integration. Zero third-party dependencies — stdlib only. Includes a general-purpose TTL store subpackage (`store`) and a distributed RBAC subpackage (`rbac`) built on top. Supports global (international) and China regions, environment variable injection, lazy-connection with auto-reconnect, concurrent-safe clients, binary-safe Get/Put, JSON helpers, paginated List, and a CLI tool (`kvdb-cli`)."
license: MIT
user-invocable: true
disable-model-invocation: false
---

# darkit-kv — EdgeOne Pages KV Go SDK

## What is kv?

`kv` (module `cnb.cool/svn/kv`) is the Go port of the EdgeOne CLI's built-in `kv-client`. It covers two planes:

1. **Control plane** — fetches and decrypts KV binding configs via the Pages API (`DescribeProjectKVBindings`, AES-256-CBC).
2. **Data plane** — interacts with KV storage over RESP/TCP (`AUTH`, `SELECT`, `oget`, `oset`, `odel`, `list`).

**Key properties**: zero third-party dependencies, single-TCP-connection-per-client with mutex-guaranteed concurrency safety, lazy connection with auto-reconnect on network errors, binary-safe value handling (fixes a known JS bug).

## Import Path

```go
import kv "cnb.cool/svn/kv"              // root package — control plane + data plane client
import kvstore "cnb.cool/svn/kv/store"   // general-purpose TTL KV store
import "cnb.cool/svn/kv/rbac"            // distributed RBAC module
```

## Core API Reference

### Region Constants & Types

```go
kv.RegionGlobal  // "global"  → https://pages-api.edgeone.ai/v1
kv.RegionChina   // "china"   → https://pages-api.cloud.tencent.com/v1
kv.BindingsEnvKey // "EO_KV_BINDINGS"

type Region string
func (r Region) BaseURL() (string, error)
```

### Binding — connection configuration

```go
type Binding struct {
    Name        string `json:"name"`
    UserID      string `json:"userId"`
    UserKey     string `json:"userKey"`
    Namespace   string `json:"namespace"`
    ServiceName string `json:"serviceName"`
    ServicePort int    `json:"servicePort"`
}

func (b Binding) Validate() error
func (b Binding) Credential() string   // "userId@userKey"
func (b Binding) Address() string      // "serviceName:servicePort"
```

`ServicePort` supports both `int` and `string` JSON formats. `UnmarshalJSON` handles dual formats.

### Key & Value Validation

```go
const MaxKeyBytes  = 512
const MaxValueBytes = 25 * 1024 * 1024  // 25 MiB

// Keys: ^[a-zA-Z0-9_]+$ only, max 512 bytes
func kv.ValidateKey(key string) error
func kv.ValidatePrefix(prefix string) error  // empty allowed
func kv.ValidateCursor(cursor string) error  // empty allowed
func kv.ValidateValue(value []byte) error    // max 25 MiB
```

### Data Plane Client — `Client`

```go
type Logger interface { Printf(format string, args ...any) }
type ClientOption func(*clientConfig)

// Options
func WithConnectTimeout(timeout time.Duration) ClientOption  // default 10s
func WithCommandTimeout(timeout time.Duration) ClientOption   // default 10s
func WithLogger(logger Logger) ClientOption

// Constructor
func NewClient(binding Binding, opts ...ClientOption) (*Client, error)

// Methods
func (c *Client) Binding() Binding
func (c *Client) Close() error
func (c *Client) Get(ctx context.Context, key string) ([]byte, bool, error)
func (c *Client) GetString(ctx context.Context, key string) (string, bool, error)
func (c *Client) GetJSON(ctx context.Context, key string, target any) (bool, error)
func (c *Client) Put(ctx context.Context, key string, value []byte) error
func (c *Client) PutString(ctx context.Context, key, value string) error
func (c *Client) PutJSON(ctx context.Context, key string, value any) error
func (c *Client) Delete(ctx context.Context, key string) error
func (c *Client) List(ctx context.Context, opts kv.ListOptions) (kv.ListResult, error)

type ListOptions struct { Prefix string; Limit int; Cursor string }
type ListResult   struct { Cursor string; Complete bool; Keys []ListKey }
type ListKey      struct { Key string }
```

```go
// Quick start — read/write
client, err := kv.NewClient(binding, kv.WithConnectTimeout(10*time.Second))
if err != nil { log.Fatal(err) }
defer client.Close()

ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
defer cancel()

_ = client.PutString(ctx, "hello", "world")
val, found, err := client.GetString(ctx, "hello")
if found { log.Println(val) }

var cfg Config
ok, err := client.GetJSON(ctx, "config", &cfg)

_ = client.Delete(ctx, "hello")

// Paginated list
result, err := client.List(ctx, kv.ListOptions{Prefix: "user_", Limit: 100})
for _, k := range result.Keys { log.Println(k.Key) }
if !result.Complete {
    next, _ := client.List(ctx, kv.ListOptions{Prefix: "user_", Limit: 100, Cursor: result.Cursor})
    _ = next
}
```

### Control Plane Client — `PlaneClient`

```go
type HTTPDoer interface { Do(req *http.Request) (*http.Response, error) }
type ControlPlaneOption func(*controlPlaneConfig)

// Options
func WithPlaneBaseURL(baseURL string) ControlPlaneOption
func WithPlaneHTTPClient(client HTTPDoer) ControlPlaneOption
func WithPlaneProjectID(projectID string) ControlPlaneOption
func WithPlaneBindingName(bindingName string) ControlPlaneOption
func WithPlaneRegion(region Region) ControlPlaneOption
func WithPlaneTimeout(timeout time.Duration) ControlPlaneOption
func WithPlaneUserAgent(userAgent string) ControlPlaneOption
func WithPlaneProjectPageSize(pageSize int) ControlPlaneOption
func WithPlaneClientOptions(opts ...ClientOption) ControlPlaneOption

// Constructors
func NewPlaneClient(region Region, token string, opts ...ControlPlaneOption) (*PlaneClient, error)
func NewGlobalPlaneClient(token string, opts ...ControlPlaneOption) (*PlaneClient, error)
func NewChinaPlaneClient(token string, opts ...ControlPlaneOption) (*PlaneClient, error)

// Methods
func (c *PlaneClient) Region() Region
func (c *PlaneClient) ProjectID() string
func (c *PlaneClient) BindingName() string
func (c *PlaneClient) BaseURL() string
func (c *PlaneClient) FetchBindings(ctx context.Context, projectIDs ...string) ([]Binding, error)
func (c *PlaneClient) ResolveBinding(ctx context.Context, selector string) (Binding, error)
func (c *PlaneClient) OpenClient(ctx context.Context, selector string, opts ...ClientOption) (*Client, error)
func (c *PlaneClient) ListProjects(ctx context.Context) ([]PagesProject, error)
func (c *PlaneClient) FindProjectByNamespace(ctx context.Context, namespace string) (*ProjectBindingMatch, error)
func (c *PlaneClient) InferProjectIDByNamespace(ctx context.Context, namespace string) (string, error)

// Package-level decrypt
func DecryptBindings(encrypted string) ([]Binding, error)

type PagesProject struct {
    ProjectID, Name, ZoneID, PresetDomain, Area string
}
type ProjectBindingMatch struct { Project PagesProject; Binding Binding }
```

### One-Shot Open Functions

```go
// Open a data-plane client directly via control plane
func OpenGlobalClient(ctx context.Context, token string, opts ...ControlPlaneOption) (*Client, error)
func OpenChinaClient(ctx context.Context, token string, opts ...ControlPlaneOption) (*Client, error)
```

```go
// Recommended one-liner
client, err := kv.OpenGlobalClient(ctx, "TOKEN",
    kv.WithPlaneProjectID("pages-xxxx"),
    kv.WithPlaneBindingName("kvdb"),
    kv.WithPlaneClientOptions(
        kv.WithConnectTimeout(10*time.Second),
        kv.WithCommandTimeout(10*time.Second),
    ),
)
if err != nil { log.Fatal(err) }
defer client.Close()
```

### Registry — Multi-Binding Management

```go
func NewRegistry(bindings []Binding, opts ...ClientOption) (*Registry, error)
func (r *Registry) Names() []string
func (r *Registry) Binding(name string) (Binding, bool)
func (r *Registry) Client(name string) (*Client, error)  // lazy creation
func (r *Registry) Close() error
```

### Bootstrap / Environment Variable Functions

```go
func LoadRegistryFromEnv(opts ...ClientOption) (*Registry, bool, error)
func ConsumeRegistryFromEnv(opts ...ClientOption) (*Registry, bool, error)
func FetchRegistry(ctx context.Context, region Region, token, projectID string, cpOpts []ControlPlaneOption, clientOpts ...ClientOption) (*Registry, error)
func ParseBindingsEnvValue(raw string) ([]Binding, error)
func LoadBindingsFromEnv(name string) ([]Binding, bool, error)
func ConsumeBindingsFromEnv(name string) ([]Binding, bool, error)
func LoadDefaultBindings() ([]Binding, bool, error)
```

```go
// From EO_KV_BINDINGS (JSON or base64-encoded JSON)
registry, ok, err := kv.LoadRegistryFromEnv()
if !ok { log.Fatal("EO_KV_BINDINGS not set") }
defer registry.Close()
client, _ := registry.Client("kvdb")
```

### Error Sentinels

```go
var (
    ErrInvalidRegion  = errors.New("invalid region")
    ErrNotFound       = errors.New("kv entry not found")
    ErrClosed         = errors.New("kv client is closed")
    ErrInvalidKey     = errors.New("invalid key")
    ErrInvalidPrefix  = errors.New("invalid prefix")
    ErrInvalidCursor  = errors.New("invalid cursor")
    ErrInvalidBinding = errors.New("invalid kv binding")
    ErrValueTooLarge  = errors.New("kv value exceeds limit")
)
```

## Subpackages

### `cnb.cool/svn/kv/store` — General-Purpose TTL KV Store

Wraps the data-plane client into a Redis-style store with TTL, Exists, Keys (glob), Expire, SetKeepTTL, Clear, Ping.

**Key design**: logical keys are hex-encoded into physical keys (`namespace_a_appPrefix_d_<hex>`). TTL is simulated via `expiresAt` metadata (no server-native TTL).

```go
import kvstore "cnb.cool/svn/kv/store"

type KVClient interface {
    Get(ctx context.Context, key string) ([]byte, bool, error)
    Put(ctx context.Context, key string, value []byte) error
    Delete(ctx context.Context, key string) error
    List(ctx context.Context, opts kv.ListOptions) (kv.ListResult, error)
    Close() error
}

// Options
func WithNamespace(namespace string) Option       // default "store"
func WithAppPrefix(appPrefix string) Option       // default "default"
func WithListPageSize(pageSize int) Option        // default 200

func New(client KVClient, opts ...Option) (*Store, error)
func (s *Store) Client() KVClient
func (s *Store) Get(ctx context.Context, key string) ([]byte, error)       // nil, nil = not found
func (s *Store) Set(ctx context.Context, key string, val []byte, ttl time.Duration) error
func (s *Store) Delete(ctx context.Context, key string) error
func (s *Store) Exists(ctx context.Context, key string) (bool, error)
func (s *Store) Keys(ctx context.Context, pattern string) ([]string, error) // glob: "*", "prefix*"
func (s *Store) Expire(ctx context.Context, key string, ttl time.Duration) error
func (s *Store) TTL(ctx context.Context, key string) (time.Duration, error) // -2s=not found, -1s=no expiry
func (s *Store) SetKeepTTL(ctx context.Context, key string, val []byte) error
func (s *Store) Clear(ctx context.Context) error
func (s *Store) Ping(ctx context.Context) error
func (s *Store) Close() error
func (s *Store) SweepExpired(ctx context.Context) (SweepReport, error)

type SweepReport struct { Scanned, ExpiredDeleted int; StartedAt, FinishedAt time.Time }
func (r SweepReport) Duration() time.Duration

// Background sweeper
func WithSweepInterval(interval time.Duration) SweeperOption   // default 10m
func WithSweepRunOnStart(enabled bool) SweeperOption          // default true
func WithSweepLogger(logger SweepLogger) SweeperOption
func NewSweeper(store *Store, opts ...SweeperOption) (*Sweeper, error)
func (s *Sweeper) SweepNow(ctx context.Context) (SweepReport, error)
func (s *Sweeper) Run(ctx context.Context)  // blocks until ctx cancelled
```

```go
store, _ := kvstore.New(client,
    kvstore.WithNamespace("authstore"),
    kvstore.WithAppPrefix("billing"),
)
_ = store.Set(ctx, "satoken:token:abc", []byte("payload"), time.Hour)
val, _ := store.Get(ctx, "satoken:token:abc")  // nil = not found
keys, _ := store.Keys(ctx, "satoken:*")
```

### `cnb.cool/svn/kv/rbac` — Distributed RBAC

Builds a full RBAC graph (users, roles, permissions, many-to-many relationships) on KV's `List(prefix)` capability. Uses Base32-no-padding encoding for IDs/permissions. Dual-direction indexes for user↔role relationships.

```go
import "cnb.cool/svn/kv/rbac"

type User struct { ID string; Name string; Attributes map[string]string }
type Role struct { ID, Name, Description string; Attributes map[string]string }

// Options
func WithNamespace(namespace string) Option
func WithAppPrefix(appPrefix string) Option
func WithListPageSize(pageSize int) Option
func WithDecisionCacheTTL(ttl time.Duration) Option  // in-process cache for CheckPermission

func New(client KVClient, opts ...Option) (*Manager, error)

// User CRUD
func (m *Manager) CreateUser(ctx context.Context, user User) error
func (m *Manager) GetUser(ctx context.Context, userID string) (User, bool, error)
func (m *Manager) DeleteUser(ctx context.Context, userID string) error  // cascades relationships

// Role CRUD
func (m *Manager) CreateRole(ctx context.Context, role Role) error
func (m *Manager) GetRole(ctx context.Context, roleID string) (Role, bool, error)
func (m *Manager) DeleteRole(ctx context.Context, roleID string) error  // cascades

// User-Role
func (m *Manager) AssignRole(ctx context.Context, userID, roleID string) error
func (m *Manager) RevokeRole(ctx context.Context, userID, roleID string) error
func (m *Manager) HasRole(ctx context.Context, userID, roleID string) (bool, error)
func (m *Manager) GetRolesForUser(ctx context.Context, userID string) ([]string, error)
func (m *Manager) GetUsersForRole(ctx context.Context, roleID string) ([]string, error)

// Role-Permission
func (m *Manager) GrantPermission(ctx context.Context, roleID, permission string) error
func (m *Manager) RevokePermission(ctx context.Context, roleID, permission string) error
func (m *Manager) RoleHasPermission(ctx context.Context, roleID, permission string) (bool, error)
func (m *Manager) GetPermissionsForRole(ctx context.Context, roleID string) ([]string, error)

// Authorization (with wildcard fallback: "article.read" → checks "article.*")
func (m *Manager) CheckPermission(ctx context.Context, userID, permission string) (bool, error)

// AuthAdapter — bridges RBAC to auth-framework-style loaders
type AuthCacheInvalidator interface {
    InvalidateAuthorization(ctx context.Context, loginID string) error
}

func WithAuthOperationTimeout(timeout time.Duration) AuthAdapterOption
func WithAuthUserIDResolver(resolver func(loginID string) (string, error)) AuthAdapterOption
func WithAuthLoginIDResolver(resolver func(userID string) (string, error)) AuthAdapterOption
func WithAuthAutoCreateUser(enabled bool) AuthAdapterOption
func WithAuthAutoCreateRole(enabled bool) AuthAdapterOption
func WithAuthInvalidators(invalidators ...AuthCacheInvalidator) AuthAdapterOption

func NewAuthAdapter(manager *Manager, opts ...AuthAdapterOption) (*AuthAdapter, error)
func (a *AuthAdapter) PermissionLoader(loginID string) ([]string, error)
func (a *AuthAdapter) RoleLoader(loginID string) ([]string, error)
func (a *AuthAdapter) GetRoles(ctx context.Context, loginID string) ([]string, error)
func (a *AuthAdapter) GetPermissions(ctx context.Context, loginID string) ([]string, error)
func (a *AuthAdapter) HasRole(ctx context.Context, loginID, roleID string) (bool, error)
func (a *AuthAdapter) HasPermission(ctx context.Context, loginID, permission string) (bool, error)
func (a *AuthAdapter) AssignRole(ctx context.Context, loginID, roleID string) error
func (a *AuthAdapter) RevokeRole(ctx context.Context, loginID, roleID string) error
func (a *AuthAdapter) SetRoles(ctx context.Context, loginID string, roles []string) error
func (a *AuthAdapter) GrantPermission(ctx context.Context, roleID, permission string) error
func (a *AuthAdapter) RevokePermission(ctx context.Context, roleID, permission string) error
func (a *AuthAdapter) SetRolePermissions(ctx context.Context, roleID string, permissions []string) error
func (a *AuthAdapter) InvalidateAuthorization(ctx context.Context, loginID string) error
```

## Configuration Reference

| Setting | Default | Option |
|---------|---------|--------|
| Connect timeout | 10s | `WithConnectTimeout` |
| Command timeout | 10s | `WithCommandTimeout` |
| Control plane HTTP timeout | 15s | `WithPlaneTimeout` |
| Control plane User-Agent | `EdgeOne-KV-Client-Go By:ZiShuo` | `WithPlaneUserAgent` |
| Project page size | 100 | `WithPlaneProjectPageSize` |
| Store list page size | 200 | `store.WithListPageSize` |
| Store namespace | `"store"` | `store.WithNamespace` |
| Store app prefix | `"default"` | `store.WithAppPrefix` |
| Sweep interval | 10m | `store.WithSweepInterval` |
| RBAC namespace | `"rbac"` | `rbac.WithNamespace` |
| RBAC app prefix | `"default"` | `rbac.WithAppPrefix` |
| Decision cache TTL | disabled | `rbac.WithDecisionCacheTTL` |
| Auth operation timeout | 10s | `rbac.WithAuthOperationTimeout` |

**Timeout priority**: `final deadline = min(Client.commandTimeout, Context.Deadline())`.

## Error Handling

- All errors are `error` interface values; check with `errors.Is()` for sentinels.
- `Get`/`GetString`/`GetJSON` return `(found bool)` — `false` means key absent (not an error).
- `Delete` is idempotent — missing keys produce no error.
- Data-plane: network errors auto-close the connection; next request triggers reconnect.
- After `Close()`, all operations return `ErrClosed`.
- Control-plane errors include `code`, `message`, and `requestId`.

## Best Practices

1. **Use `OpenGlobalClient` / `OpenChinaClient`** for one-shot client creation (recommended).
2. **Use `Registry`** when multiple KV bindings exist; call `Close()` in shutdown hooks.
3. **Use `ConsumeRegistryFromEnv`** in production to clear sensitive env vars after loading.
4. **Always `defer client.Close()`** or `defer registry.Close()` — avoids leaked TCP connections.
5. **Set `context.WithTimeout`** on every request; the client takes the earlier of its config timeout vs context deadline.
6. **Keys are `^[a-zA-Z0-9_]+$` only** — no `-`, `:`, `.`, `/`, or spaces. Use `store` subpackage if you need arbitrary key characters.
7. **`store` subpackage** provides TTL simulation; pair with `Sweeper` for background cleanup.
8. **`rbac` subpackage** enables `WithDecisionCacheTTL(5*time.Second)` for high-frequency auth checks.
9. **For RBAC with auth frameworks**: use `AuthAdapter` with `PermissionLoader`/`RoleLoader` as drop-in loaders.
10. **For multi-app isolation**: set matching `WithAppPrefix("myapp")` on both `store` and `rbac`.

## Code Generation Guidelines

When generating code using this SDK:

- **Import alias**: use `kv "cnb.cool/svn/kv"` (aliased as `kv`).
- **Subpackage aliases**: use `kvstore "cnb.cool/svn/kv/store"` and `"cnb.cool/svn/kv/rbac"` (unaliased).
- **Context propagation**: always pass `ctx` from HTTP handlers; set explicit timeouts.
- **Error wrapping**: use `fmt.Errorf("...: %w", err)` to preserve error chains.
- **No external dependencies**: this SDK is stdlib-only — do not add third-party deps when writing code that imports it.
- **Global vs China**: use `OpenGlobalClient` / `OpenChinaClient` based on the user's region. Default to global unless told otherwise.
- **Lazy connections**: `NewClient` and `Registry.Client` are lazy — the TCP connection is established on first command. `Close()` is still required.

## Bundled Resources

The following resource files are available. Read them when the task matches the described scenario.

### Code Templates (assets/)
- `assets/kv-client.go.tmpl` — Use when setting up a KV client with OpenGlobalClient, basic Get/Put/Delete/List operations, string helpers, JSON helpers, and error handling.
- `assets/registry-env.go.tmpl` — Use when loading KV bindings from environment variables (EO_KV_BINDINGS), multi-binding registry setup, fetching from control plane, or graceful shutdown.
- `assets/store-ttl.go.tmpl` — Use when working with the store subpackage: TTL operations, glob key listing, Keys pattern matching, and background Sweeper for expired key cleanup.
- `assets/rbac-setup.go.tmpl` — Use when setting up a complete RBAC system: user/role/permission CRUD, role assignment, permission checking with wildcard support, and decision cache configuration.
- `assets/rbac-auth-adapter.go.tmpl` — Use when integrating RBAC with auth frameworks: AuthAdapter creation, PermissionLoader/RoleLoader interfaces, userID resolution, auto-create, and HTTP middleware.

### Reference Documentation (references/)
- `references/store-detail.md` — Read when the user asks about store key encoding, TTL simulation internals, Sweeper behavior, or store performance characteristics.
- `references/rbac-detail.md` — Read when the user asks about RBAC key encoding, dual-direction indexes, wildcard permission matching, decision cache behavior, or AuthAdapter internals.
