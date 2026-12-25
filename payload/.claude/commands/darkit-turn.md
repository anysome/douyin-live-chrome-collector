---
name: darkit-turn
description: "Use this skill whenever code integrates, configures, or debugs `github.com/darkit/turn` — a Go TURN/STUN relay server built on pion/turn v5, with functional-options config, RFC 5766 UDP relay + RFC 6062 TCP relay, port-range allocation, REST-style external auth (HMAC credentials), internal auth, per-peer deny lists (SSRF protection), TLS (TURNS-over-TCP), and a ServerManager for user lifecycle. Triggers on: building a TURN/STUN server, `turn.New`/`WithRealm`/`WithPortRange`/`WithExternalIP`/`WithExternalAuth`/`WithTLS`/`WithDenyPeers`, `ServerBuilder.Start`/`StartTLS`, `ServerManager` (CreateUser/DisableUser/CleanupInactiveUsers), `RelayAddressGeneratorPortRange`, ipdns providers (static IP / DNS / STUN probe), or relay allocation/permission/credential issues. Use it even when the user just says 'stand up a TURN relay in Go', 'STUN server with external IP', 'WebRTC TURN with auth', or names the module without spelling out the API."
allowed-tools: Read
---

读取以下技能文档，根据内容为用户提供专业指导：

```
~/.claude/skills/darkit-turn/SKILL.md
```
