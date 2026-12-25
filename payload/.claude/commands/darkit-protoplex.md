---
name: darkit-protoplex
description: "Use this skill whenever code integrates, configures, or debugs `github.com/darkit/protoplex` — a single-port protocol-multiplexing (protocol-demux) reverse proxy that sniffs the first bytes of each TCP connection and routes it to a per-protocol backend. Triggers on: building a protoplex proxy, `NewProtocolManager`/`RunServer`/`AddProtocol`, registering protocols (HTTP/TLS/SSH/MQTT/Redis/WebSocket/RTSP/RTMP/SIP/DNS/FTP/SMTP/SOCKS4/5/OpenVPN/RDP/TURN), zero-forwarding internal service adapters (`CreateInternalProtocol`), YAML config + hot-reload (`config.Open`/`ApplyConfig`), connection-pool tuning (`PoolConfig`), rate-limit/IP-allowlist/DDoS security (`SecurityConfig`), Prometheus metrics/health endpoints (`NewMetricsExporter`/`NewHealthChecker`), or distributed deployment (`DistributedManager`, load balancers, service registry). Use it even when the user just says 'route multiple protocols on one port', 'sniff protocol and proxy', or names the module without spelling out the API."
allowed-tools: Read
---

读取以下技能文档，根据内容为用户提供专业指导：

```
~/.claude/skills/darkit-protoplex/SKILL.md
```
