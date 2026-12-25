---
name: darkit-proxy
description: Production integration guide for github.com/darkit/proxy, a Go multi-protocol proxy library. Use this skill whenever a user wants to embed or configure darkit/proxy in another Go project, enable HTTP/HTTPS CONNECT/SOCKS4/SOCKS5/SOCKS5 UDP, configure SNI passthrough routes, use DNS-directed Ingress Proxy with HTTP Host / TLS SNI routing, listen on multiple ports with one Hub, use TCP/UDP transparent proxying, add policy engine rules and hot reload, emit JSON Lines access logs or policy audit logs, expose Prometheus metrics, wire context-driven lifecycle shutdown, tune forwarding performance, or prepare production-safe proxy deployment code.
license: MIT
user-invocable: true
disable-model-invocation: false
---

# Darkit Proxy Integration

Use this skill to integrate `github.com/darkit/proxy` into Go services or CLIs with production-oriented defaults. Prefer the public package API; do not import `github.com/darkit/proxy/internal/...` from external projects.

## Integration workflow

1. Inspect the target project's Go version, module path, service lifecycle, logging style, and deployment environment.
2. Pick one listener mode:
   - **Mixed explicit proxy**: HTTP, HTTPS CONNECT, SOCKS4, SOCKS5, and SOCKS5 UDP on one port.
   - **SNI passthrough**: direct TLS ClientHello routing without TLS termination.
   - **DNS-directed ingress**: HTTP Host and TLS SNI routing after DNS records point at the proxy; usually one Hub listens on `80, 443`.
   - **Transparent proxy**: Linux REDIRECT / TPROXY traffic interception for TCP and optional UDP.
3. Build a `proxy.NewHub(...)` option list with explicit limits, DNS, management API key, and shutdown handling.
4. Validate incompatible options before suggesting code: SNI / ingress / transparent proxy require a plaintext listener and must not be combined with listener-side `WithTLS`.
5. Add tests or smoke commands that prove the selected mode works.

## Public API surface to prefer

```go
import "github.com/darkit/proxy"

hub := proxy.NewHub(
    proxy.WithPort(1080),
    proxy.WithMaxConnections(5000),
    proxy.WithIdleTimeout(10*time.Minute),
    proxy.WithDNSServers("8.8.8.8:53", "1.1.1.1:53"),
    proxy.WithAccessLogPath("/var/log/darkit-proxy/access.jsonl"),
    proxy.WithPolicyAuditLogPath("/var/log/darkit-proxy/policy-audit.jsonl"),
    proxy.WithManagement(true, 8080),
    proxy.WithManagementAPIKey("replace-with-long-random-key"),
)
```

`WithPort` is variadic. Use `proxy.WithPort(1080)` for a single mixed explicit proxy port, or `proxy.WithPort(80, 443)` when one Hub should serve multiple listener ports with shared policy, logging, metrics, and lifecycle.

Lifecycle pattern:

```go
ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
defer stop()

hub := proxy.NewHub(/* options */)
if err := hub.RunWithGracefulShutdown(ctx, 10*time.Second); err != nil {
    return err
}
```

Use `StartWithContext(ctx)` + `GracefulStop(timeout)` only when the host application already owns a larger lifecycle supervisor and needs manual sequencing across multiple services.

For custom logging, implement the public `proxy.Logger` interface in the consuming project. Avoid examples that import `internal/logger`; Go's `internal` visibility makes that invalid outside the module tree.

## Explicit proxy mode

Use explicit mode when clients can configure HTTP_PROXY / HTTPS_PROXY / SOCKS.

```go
hub := proxy.NewHub(
    proxy.WithPort(1080),
    proxy.WithMaxConnections(10000),
    proxy.WithIdleTimeout(15*time.Minute),
    proxy.WithAuth("admin", "change-me"),
    proxy.WithDNSServers("8.8.8.8:53", "1.1.1.1:53"),
    proxy.WithManagement(true, 8080),
    proxy.WithManagementAPIKey("replace-with-long-random-key"),
)
```

Notes:
- HTTP, HTTPS CONNECT, SOCKS4, SOCKS5, and SOCKS5 UDP are automatically detected on the mixed port.
- SOCKS5 UDP uses standard `UDP ASSOCIATE`; SOCKS4 has no standard UDP command.
- Keep management bound to localhost and set an API key for production.

## SNI passthrough mode

Use SNI passthrough when direct TLS connections should be routed by ClientHello `ServerName` without decrypting traffic.

```go
hub := proxy.NewHub(
    proxy.WithPort(443),
    proxy.WithSNIProxy(true),
    proxy.WithSNIRoute("api.example.com", "10.0.1.10:443"),
    proxy.WithSNIRoute("*.internal.example.com", "10.0.2.10:8443"),
    proxy.WithSNIRoute("api.*.corp.example", "10.0.3.10:443"),
    proxy.WithSNIRoute("*.*.corp.example", "10.0.3.20:443"),
    proxy.WithSNIDefaultPort(443),
    proxy.WithSNIAllowedClientCIDRs("10.0.0.0/8", "192.168.0.0/16"),
)
```

Routing rules:
- Exact route wins before wildcard route.
- Wildcards are label-based: `api.*.example.com` and `*.*.example.com` are valid; `api*.example.com` is not.
- If no route matches, the proxy forwards to `SNI host:DefaultPort`.
- SNI passthrough cannot be combined with listener-side `WithTLS` because it needs the original ClientHello.

## DNS-directed ingress mode

Use ingress mode when DNS records for application domains point directly to the proxy host. HTTP requests are routed by `Host`; HTTPS connections are routed by TLS ClientHello SNI and remain end-to-end encrypted.

```go
hub := proxy.NewHub(
    proxy.WithPort(80, 443),
    proxy.WithIngressRoute("app.example.com", proxy.IngressRoute{
        HTTP:  "10.0.1.10:80",
        HTTPS: "10.0.1.10:443",
    }),
    proxy.WithHTTPIngressRoute("static.example.com", "10.0.1.20:80"),
    proxy.WithHTTPSIngressRoute("api.*.example.com", "10.0.1.30:443"),
    proxy.WithAccessLogPath("/var/log/darkit-proxy/access.jsonl"),
)
```

CLI equivalent:

```bash
./bin/proxy -port 80,443 \
  -ingress-route "app.example.com=http=10.0.1.10:80|https=10.0.1.10:443" \
  -ingress-route "api.*.example.com=https=10.0.1.30:443"
```

Routing rules:
- Exact host rules win before wildcard rules.
- Wildcards are full-label only: `*.example.com`, `api.*.example.com`, and `*.*.example.com` are valid; `api*.example.com` is not.
- Upstreams must be explicit `host:port` values. Do not point upstreams back at the public DNS name that already resolves to the proxy.
- Unmatched HTTP ingress requests return `502 Bad Gateway` to prevent loops.
- HTTPS ingress reuses the SNI router; explicit `WithSNIRoute(...)` entries win when the same host pattern is also present in ingress.
- HTTPS ingress cannot see HTTPS paths, headers, or bodies.
- Ingress can coexist with explicit HTTP proxy, HTTPS CONNECT, SOCKS4/5, and SOCKS5 UDP auto-detection on the same listener ports.

## Transparent proxy mode

Use transparent mode on Linux when clients should not configure a proxy. Deployment rules must direct traffic into the proxy process.

```go
hub := proxy.NewHub(
    proxy.WithPort(1080),
    proxy.WithTransparentProxy(true),
    proxy.WithTransparentMode(proxy.TransparentModeRedirect), // or TransparentModeTPROXY
    proxy.WithTransparentFallback(true),
    proxy.WithTransparentUDP(true),
    proxy.WithTransparentUDPIdleTimeout(30*time.Second),
    proxy.WithTransparentUDPMaxSessions(4096),
)
```

TCP behavior:
- HTTP plaintext uses HTTP forwarding.
- TLS ClientHello uses SNI Proxy when enabled; otherwise it can fall back to original destination passthrough.
- Unknown TCP falls back to original destination passthrough when enabled.

UDP behavior:
- UDP transparent proxy is opt-in via `WithTransparentUDP(true)`.
- Sessions are keyed by `client tuple + original destination`.
- Idle timeout and max sessions are resource controls; set them explicitly for gateways.

Linux REDIRECT example:

```bash
iptables -t nat -A PREROUTING -p tcp -j REDIRECT --to-ports 1080
iptables -t nat -A PREROUTING -p udp -j REDIRECT --to-ports 1080
```

Local OUTPUT must exclude the proxy process to avoid loops:

```bash
iptables -t nat -A OUTPUT -p tcp -m owner ! --uid-owner proxy \
  -j REDIRECT --to-ports 1080
```

Linux TPROXY example:

```bash
iptables -t mangle -A PREROUTING -p tcp -j TPROXY \
  --on-port 1080 --tproxy-mark 0x1/0x1
iptables -t mangle -A PREROUTING -p udp -j TPROXY \
  --on-port 1080 --tproxy-mark 0x1/0x1
ip rule add fwmark 1 lookup 100
ip route add local 0.0.0.0/0 dev lo table 100
```

Transparent mode cannot be combined with listener-side `WithTLS`.

## Policy engine, access logs, and audit logs

Use policy rules when the embedding project needs production guardrails such as domain allow/deny lists, CIDR isolation, port restrictions, or audit-friendly enforcement. Policy checks run before upstream dialing for TCP flows and before UDP target forwarding for UDP flows.

```go
hub := proxy.NewHub(
    proxy.WithAccessLogPath("/var/log/darkit-proxy/access.jsonl"),
    proxy.WithPolicyAuditLogPath("/var/log/darkit-proxy/policy-audit.jsonl"),
    proxy.WithPolicyConfig(proxy.PolicyConfig{
        Enabled:       true,
        DefaultAction: proxy.PolicyActionAllow,
        Rules: []proxy.PolicyRule{
            {
                Name:      "deny-api-env",
                Action:    proxy.PolicyActionDeny,
                Priority:  10,
                Protocols: []string{"http", "https_connect", "sni_tls", "socks5", "transparent_tcp"},
                Domains:   []string{"api.*.example.com", "*.*.corp.example.com"},
                Ports:     []int{80, 443},
            },
            {
                Name:      "deny-private-redis",
                Action:    proxy.PolicyActionDeny,
                Priority:  20,
                DestCIDRs: []string{"10.0.0.0/8", "192.168.0.0/16"},
                Ports:     []int{6379},
            },
        },
    }),
)
```

Rule semantics:
- Rules are evaluated by ascending `Priority`; stable order applies for equal priority.
- Non-empty fields in one rule are ANDed; multiple values in one field are ORed.
- `Domains` use full-label wildcard matching: `*.example.com`, `api.*.example.com`, and `*.*.example.com` are valid; partial labels like `api*.example.com` are invalid.
- Access logs are JSON Lines containing protocol, source, destination, SNI/host when available, policy decision/rule, byte counters, duration, and error.
- Use `WithAccessLog(true)` for stdout in containers, or `WithAccessLogPath(...)` for file-based deployments.
- Policy audit logs are separate JSON Lines records for policy hot reloads. They include actor, request path, before / after summaries, attempted config for failures, diff for successes, and sanitized error text.
- API keys are never logged raw; management API audit actors use a stable hash prefix such as `api_key:<fingerprint>`.
- Use `WithPolicyAuditLog(true)` for stdout in containers, or `WithPolicyAuditLogPath(...)` for file-based deployments.

Hot reload and management API:

```go
if err := hub.UpdatePolicyConfig(proxy.PolicyConfig{
    Enabled:       true,
    DefaultAction: proxy.PolicyActionAllow,
    Rules: []proxy.PolicyRule{
        {Name: "deny-api", Action: proxy.PolicyActionDeny, Domains: []string{"api.*.example.com"}},
    },
}); err != nil {
    return err
}
```

```bash
curl -H "X-API-Key: replace-with-long-random-key" http://127.0.0.1:8080/policy
curl -H "X-API-Key: replace-with-long-random-key" \
  -H "Content-Type: application/json" \
  -X PUT http://127.0.0.1:8080/policy \
  -d '{"enabled":true,"default_action":"allow","rules":[{"name":"deny-api","action":"deny","domains":["api.*.example.com"]}]}'
curl -H "X-API-Key: replace-with-long-random-key" http://127.0.0.1:8080/metrics/prometheus
```

Prometheus notes:
- Use `hub.GetPrometheusMetrics()` for embedded scrape surfaces.
- The management API exposes `/metrics/prometheus` and `/metrics?format=prometheus`.
- Keep metric labels low-cardinality; use access logs for host/SNI/domain-level analysis.

Audit notes:
- Management `PUT /policy` logs both successful and failed changes when policy audit logging is enabled.
- Embedded `hub.UpdatePolicyConfig(...)` logs actor `embedded`.
- Treat audit log paths as sensitive operational data; use file permissions, rotation, and retention controls in the host deployment.

## Production checklist

Before delivering integration code, verify these points:

- Use only public `github.com/darkit/proxy` imports in external projects.
- Set `WithMaxConnections`, `WithIdleTimeout`, DNS servers, and management API key explicitly.
- Add authentication for public explicit proxy listeners.
- Restrict SNI passthrough clients with `WithSNIAllowedClientCIDRs` unless the listener is private.
- For DNS-directed ingress, prefer `WithPort(80, 443)` and explicit `WithIngressRoute(...)` upstreams; verify DNS records do not create upstream loops.
- Add policy rules for forbidden internal CIDRs, sensitive ports, and domain deny lists before exposing the proxy broadly.
- Use the `/policy` management endpoint for atomic hot reload; reject invalid updates and keep the previous snapshot active.
- Scrape `/metrics/prometheus` from the management listener and keep the endpoint protected by API key / localhost binding.
- Enable access logs and ship them to the deployment's log pipeline; avoid logging secrets in surrounding application code.
- Enable policy audit logs for production change accountability and ship them to a lower-volume audit pipeline.
- Exclude the proxy process from local transparent REDIRECT rules to avoid routing loops.
- Choose conservative UDP session limits for gateways.
- Wire shutdown through `RunWithGracefulShutdown`; use `StartWithContext` and `GracefulStop` only for custom supervisors.
- Keep user-facing runtime strings and logs in English when adding new CLI flags, management API errors, or example log messages.
- Run `go test ./...`, `go test -race ./...`, `go vet ./...`, and `go build ./...` after integration.

## Common pitfalls

- Do not combine `WithTLS` with SNI passthrough or transparent proxy.
- Do not combine `WithTLS` with DNS-directed ingress; ingress needs plaintext TCP to inspect HTTP Host or TLS ClientHello SNI.
- Do not claim HTTPS bodies, headers, or paths are visible in SNI passthrough; only ClientHello SNI and connection metadata are available.
- Do not use the public DNS-routed hostname itself as an ingress upstream unless split-horizon DNS guarantees it resolves away from the proxy.
- Do not implement fake SOCKS4 UDP; use SOCKS5 UDP ASSOCIATE.
- Do not reuse TCP upstream connections for arbitrary CONNECT / SOCKS / SNI tunnels; each client tunnel should map to its own upstream stream.
