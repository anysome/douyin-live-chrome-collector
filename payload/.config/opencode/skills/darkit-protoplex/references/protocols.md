# 协议：构造、匹配语义与优先级坑

## 内置协议构造函数

包 `github.com/darkit/protoplex/protocols`。每个签名都是：

```go
func NewXxxProtocol(targetAddress string, establish ...EstablishConnection) *Protocol
```

`targetAddress` 是**裸 `IP:PORT`**（如 `"127.0.0.1:6379"`），不是 URL。`establish` 可选，用于内部适配器（见 `internal-adapter.md`），一般不传。

| 构造函数 | 协议 | 默认优先级 |
|---|---|---|
| `NewHTTPWebDAVProtocol` | HTTP / WebDAV（含全部方法 + WebDAV 动词） | 10 |
| `NewWebSocketProtocol` | WebSocket 升级握手 | 11 |
| `NewTLSProtocol` | TLS / HTTPS（ClientHello） | 9 |
| `NewSSHProtocol` | SSH | — |
| `NewMQTTProtocol` | MQTT | — |
| `NewRedisProtocol` | Redis（RESP） | — |
| `NewRTSPProtocol` | RTSP | 11 |
| `NewRTMPProtocol` | RTMP | — |
| `NewSIPProtocol` | SIP | — |
| `NewDNSProtocol` | DNS（over TCP） | — |
| `NewFTPProtocol` | FTP | 6 |
| `NewSMTPProtocol` | SMTP | 6 |
| `NewSOCKS5Protocol` | SOCKS5 | — |
| `NewSOCKS4Protocol` | SOCKS4 | — |
| `NewOpenVPNProtocol` | OpenVPN | 8 |
| `NewRDPProtocol` | RDP | — |
| `NewTURNProtocol` | TURN / STUN | — |

## 三级匹配算法（`ProtocolIndex.FastMatch`）

1. **首字节预过滤**：按首包 `data[0]` 从索引取候选（O(1)）。
2. **特征匹配**：候选逐个比对 `MatchStartBytes`（前缀）→ `MatchBytes`（包含）→ `MatchRegexes`（正则）。命中即入选，按 `Priority` 降序排序。
3. **深度验证**：按优先级降序遍历入选者，第一个通过 `ValidateExtra` 的胜出并返回。

关键语义：**`ValidateExtra` 只检查 `CustomValidator`**。没有 validator 的协议在第三级恒为 true，即"只要特征匹配就通过"。

## ⚠️ 优先级遮蔽坑（最容易翻车的地方）

**规则**：优先级只是 tie-break，真正消歧靠 `CustomValidator`。一个**无 validator 的高优先级泛化协议**会短路吃掉所有与它共享前缀的专用协议。

典型例子：
- WebSocket 握手本质是合法的 HTTP `GET ... HTTP/1.1`，与 HTTP 共享 `GET ` 前缀。
- RTSP 的首个 `OPTIONS` 请求与 HTTP 的 `OPTIONS` 方法共享前缀。

若 HTTP（无 validator）优先级 ≥ WebSocket/RTSP，则第三级里 HTTP 永远先通过并返回，WebSocket/RTSP **实际不可达**。

**正确设计**：带 validator 的专用协议优先级高于泛化 HTTP，让它们先做深度验证；验证不通过再回落到 HTTP 兜底。内置默认已排好：

```
WebSocket = 11, RTSP = 11   （各带 CustomValidator）
HTTP/WebDAV = 10            （无 validator，泛化兜底）
TLS = 9, OpenVPN = 8 ...
```

只要你**同时**注册 HTTP 和 WebSocket/RTSP，就依赖这个顺序。别手动把 HTTP 抬到 11 以上。

## 自定义协议

两条路：

**A. 直接构造 `Protocol` 结构体**（完全控制）：

```go
import "github.com/darkit/protoplex/protocols"

myProto := &protocols.Protocol{
	Name:            "myproto",
	Target:          "127.0.0.1:1234",
	MatchStartBytes: [][]byte{{0xCA, 0xFE}},        // 首包前缀
	// MatchBytes / MatchRegexes 亦可
	NoComparisonAfterBytes: 512,                     // 只看前 512 字节
	Priority:        12,                             // 高于会撞前缀的其它协议
	CustomValidator: func(data []byte) bool {         // 深度消歧，务必写！
		return len(data) >= 4 && data[2] == 0x01
	},
}
pm.AddProtocol(myProto)
```

**若你的协议会与已注册协议撞首字节前缀，一定要给 `CustomValidator`**，否则要么被别人吃掉，要么吃掉别人。

**B. 注册到工厂供配置驱动**（让 YAML 能引用它）：

```go
protoplex.RegisterProtocol("myproto", func(target string) *protocols.Protocol {
	return &protocols.Protocol{Name: "myproto", Target: target, /* ... */}
})
// 之后 YAML 里写 type: "myproto" 即可（见 config.md）
```

`Protocol` 关键字段：

| 字段 | 含义 |
|---|---|
| `MatchStartBytes [][]byte` | 首包前缀集合（任一命中即匹配） |
| `MatchBytes [][]byte` | 首包**包含**子串集合 |
| `MatchRegexes []*regexp.Regexp` | 正则集合（最慢，兜底用） |
| `NoComparisonBeforeBytes int` | 在此偏移前不比对（0=从头） |
| `NoComparisonAfterBytes int` | 只看前 N 字节（0=不限） |
| `Priority int` | 优先级，仅做 tie-break |
| `CustomValidator func([]byte) bool` | 深度消歧，共享前缀时必写 |
| `EstablishConnection []EstablishConnection` | 内部适配器 hook（见 internal-adapter.md） |

## ProtocolManager 协议表操作

```go
pm.AddProtocol(p)                 // 加一条
pm.AddProtocols(p1, p2, p3)       // 批量
pm.RemoveProtocol("HTTP/WebDAV")  // 按 Name 删，返回 bool
pm.UpdateProtocol("ssh", newP)    // 替换，返回 bool
pm.GetProtocols()                 // 快照副本
pm.IdentifyProtocol(firstBytes)   // 只识别不转发，返回协议名或 "UNKNOWN"（调试用）
```

这些操作都是并发安全的（内部 `RWMutex` 保护）。
