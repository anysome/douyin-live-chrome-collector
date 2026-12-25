# darkit-mqttx API 参考

全量 API 速查，按模块组织。所有签名基于源码核实（v0.x，2026-06）。包名 `mqttx`，导入路径 `github.com/darkit/mqttx`。

## 目录
- [Manager](#manager)
- [Session](#session)
- [Route / AdvancedRoute](#route--advancedroute)
- [Forwarder](#forwarder)
- [Options / 连接属性](#options--连接属性)
- [Builder](#builder)
- [TLS / EnhancedTLSConfig](#tls--enhancedtlsconfig)
- [Payload 编解码 / 加密](#payload-编解码--加密)
- [MQTT 5.0 compatibility helpers](#mqtt-50-compatibility-helpers)
- [错误处理](#错误处理)
- [事件系统](#事件系统)
- [指标 / Prometheus](#指标--prometheus)
- [存储](#存储)
- [健康检查](#健康检查)
- [过滤器 / 转换器](#过滤器--转换器)
- [常量](#常量)

---

## Manager

```go
func NewSessionManager() *Manager

func (m *Manager) SetLogger(logger Logger) Logger
func (m *Manager) Close()                                    // 终态：清空会话 + 断开；之后 AddSession 返回 ErrManagerClosed

// 会话生命周期
func (m *Manager) AddSession(opts *Options) error           // 创建+连接（错误返回）
func (m *Manager) RemoveSession(name string) error          // 断开+移除+清理熔断器
func (m *Manager) Session(name string) (*Session, error)
func (m *Manager) ListSessions() []string
func (m *Manager) DisconnectSession(ctx context.Context, name string) error
func (m *Manager) DisconnectAll()

// 等待就绪
func (m *Manager) WaitForSession(name string, timeout time.Duration) error
func (m *Manager) WaitForAllSessions(timeout time.Duration) error

// 发布
func (m *Manager) PublishTo(sessionName, topic string, payload []byte, qos byte) error
func (m *Manager) PublishRetainedTo(sessionName, topic string, payload []byte, qos byte) error
func (m *Manager) PublishToWithOptions(sessionName, topic string, payload []byte, qos byte, retained bool) error
func (m *Manager) PublishToAll(topic string, payload []byte, qos byte) []error
func (m *Manager) PublishRetainedToAll(topic string, payload []byte, qos byte) []error
func (m *Manager) PublishToAllWithOptions(topic string, payload []byte, qos byte, retained bool) []error

// 订阅（底层；推荐用 Route）
func (m *Manager) SubscribeTo(sessionName, topic string, handler MessageHandler, qos byte) error
func (m *Manager) SubscribeToWithID(sessionName, topic string, handler MessageHandler, qos byte) (uint64, error)
func (m *Manager) SubscribeAll(topic string, handler MessageHandler, qos byte) []error
func (m *Manager) SubscribeAllWithID(topic string, handler MessageHandler, qos byte) (map[string]uint64, []error)
func (m *Manager) UnsubscribeTo(name string, topic string) error
func (m *Manager) UnsubscribeAll(topic string) []error

// Route（消息路由，推荐）
func (m *Manager) Handle(topic string, handler func(*Message)) *Route
func (m *Manager) HandleTo(session, topic string, handler func(*Message)) (*Route, error)
func (m *Manager) Listen(topic string) (chan *Message, *Route)
func (m *Manager) ListenTo(session, topic string) (chan *Message, *Route, error)

// 高级 Route（带过滤器/转换器）
func (m *Manager) HandleWithConfig(config RouteConfig, handler func(*Message)) *AdvancedRoute
func (m *Manager) HandleToWithConfig(config RouteConfig) (*AdvancedRoute, error)
func (m *Manager) ListenWithConfig(config RouteConfig) (chan *Message, *AdvancedRoute)
func (m *Manager) ListenToWithConfig(config RouteConfig) (chan *Message, *AdvancedRoute, error)

// 事件 / 指标 / 健康
func (m *Manager) OnEvent(eventType string, handler func(event Event)) func()  // 返回取消订阅
func (m *Manager) Metrics() map[string]interface{}
func (m *Manager) HealthCheck(ctx context.Context) (*ManagerHealthReport, error)
func (m *Manager) SetHealthCheckConfig(config HealthCheckConfig)

// 错误恢复 / 熔断
func (m *Manager) RegisterError(sessionName string, err error, category ErrorCategory) *ErrorInfo
func (m *Manager) ActiveErrors() []*ErrorInfo
func (m *Manager) ErrorStats() map[string]interface{}
func (m *Manager) SetMaxRetries(category ErrorCategory, count int)
func (m *Manager) ClearRecoveredErrors() int
```

---

## Session

```go
// 发布
func (s *Session) Publish(topic string, payload []byte, qos byte) error
func (s *Session) PublishWithContext(topic string, payload []byte, qos byte, retained bool) error   // 保留消息用此（retained=true）

// 订阅
func (s *Session) Subscribe(topic string, handler MessageHandler, qos byte) error
func (s *Session) SubscribeWithID(topic string, handler MessageHandler, qos byte) (uint64, error)  // 返回 subID
func (s *Session) Unsubscribe(topics ...string) error              // 移除该 topic 全部 handler + broker 取消
func (s *Session) UnsubscribeByID(topic string, subID uint64) error // 仅解绑单个；非最后一名不影响 broker；不存在则 no-op

// 共享订阅 helper：订阅 $share/<group>/<topic>，需 broker 支持
func (s *Session) SubscribeShared(group, topic string, handler MessageHandler, qos byte) error
func (s *Session) UnsubscribeShared(group, topic string) error

// 连接生命周期
func (s *Session) Reconnect(ctx context.Context) error
func (s *Session) Disconnect()
func (s *Session) IsConnected() bool

// 状态 / 指标
func (s *Session) Status() string                // "disconnected"/"connecting"/"connected"/"reconnecting"/"closed"
func (s *Session) SessionStatus() uint32         // StatusDisconnected=0 ... StatusClosed=4
func (s *Session) Metrics() map[string]interface{}
func (s *Session) ResetMetrics()
func (s *Session) PrometheusMetrics() string
func (s *Session) IsSubscribed(topic string) bool
func (s *Session) SubscribedTopics() []string
func (s *Session) SubscriptionCount() int

// 访问器
func (s *Session) Name() string
func (s *Session) ClientID() string
func (s *Session) Brokers() []string
func (s *Session) Options() *Options
func (s *Session) IsPersistent() bool
```

**Message 类型**（路由回调收到的）：
```go
type Message struct {
    Topic      string
    Payload    []byte
    QoS        byte
    Retained   bool
    Duplicate  bool
    MessageID  uint16
    Timestamp  time.Time
    Properties map[string]interface{}
}
func (m *Message) PayloadString() string
func (m *Message) PayloadJSON(v interface{}) error
```

---

## Route / AdvancedRoute

```go
// Route（Handle/HandleTo/Listen/ListenTo 返回）
func (r *Route) Stop()                    // 必须调用（defer）；按 subID 精确解绑，关闭 messages channel
func (r *Route) Stats() RouteStats
func (r *Route) DeadLetters() []DeadLetterEntry
func (r *Route) ConsumeDeadLetters(handler DeadLetterHandler)

// AdvancedRoute（HandleWithConfig 等返回，嵌入 Route）
func (r *AdvancedRoute) AddFilter(filter MessageFilter)
func (r *AdvancedRoute) AddTransformer(transformer MessageTransformer)
// 同时继承 Route 的 Stop/Stats/DeadLetters 等

type RouteConfig struct {
    Topic        string
    QoS          byte
    Filters      []MessageFilter
    Transformers []MessageTransformer
    BufferSize   int                 // 仅 Listen 模式有效
    Description  string
    SessionName  string              // 空表示所有会话
    Handler      func(*Message)
}

type RouteStats struct {
    MessagesReceived, MessagesDropped, DeadLetters, BytesReceived uint64
    LastMessageTime, LastError time.Time
    ErrorCount uint64
}

type DeadLetterPolicy struct {
    Enabled    bool
    MaxEntries int            // <=0 不限
    Retention  time.Duration  // <=0 不限
}
type DeadLetterEntry struct {
    SourceTopic, TargetTopic string
    Payload []byte
    QoS byte
    Reason, Error string
    AttemptedAt time.Time
}
type DeadLetterHandler func(entry DeadLetterEntry)
```

---

## Forwarder

```go
func NewForwarder(config ForwarderConfig, manager *Manager) (*Forwarder, error)

type ForwarderConfig struct {
    Name          string
    SourceSession string
    SourceTopics  []string
    TargetSession string
    TopicMap      map[string]string   // 精确映射；未命中则用原 topic
    QoS           byte
    BufferSize    int                 // 默认 100
    Enabled       bool                // true 时 Register 自动 Start
    DeadLetter    *DeadLetterPolicy
}

func (sf *Forwarder) Start() error
func (sf *Forwarder) Stop()
func (sf *Forwarder) IsRunning() bool
func (sf *Forwarder) Metrics() map[string]interface{}   // received/sent/dropped/dead_letters/...
func (sf *Forwarder) DeadLetters() []DeadLetterEntry
func (sf *Forwarder) ConsumeDeadLetters(handler DeadLetterHandler)

// 注册表（推荐用法）
func NewForwarderRegistry(manager *Manager) *ForwarderRegistry
func (sfr *ForwarderRegistry) Register(config ForwarderConfig) (*Forwarder, error)
func (sfr *ForwarderRegistry) Unregister(name string) error
func (sfr *ForwarderRegistry) Get(name string) (*Forwarder, error)
func (sfr *ForwarderRegistry) List() []string
func (sfr *ForwarderRegistry) AllMetrics() map[string]map[string]interface{}
func (sfr *ForwarderRegistry) StopAll()

// Builder 风格（可选）
func NewForwarderBuilder(name string) *ForwarderBuilder   // 链式方法见 builder.go
```

---

## Options / 连接属性

```go
type Options struct {
    Name            string
    Brokers         []string
    Username, Password, ClientID string
    TLS             *TLSConfig
    EnhancedTLS     *EnhancedTLSConfig
    ConnectProps    *ConnectProps
    Topics          []TopicConfig          // 预订阅（连接成功后自动注册）
    Performance     *PerformanceOptions
    Storage         *StorageOptions
    ProtocolVersion byte                   // 当前运行时仅支持 MQTT311=4；MQTT50 会 Validate 失败
    MQTT5           *MQTT5Options          // 兼容配置字段；运行时会话带 MQTT5 会 Validate 失败
}

func DefaultOptions() *Options
func (o *Options) Validate() error
func (o *Options) Clone() *Options
func (o *Options) ConfigureTLS() (*tls.Config, error)
func (o *Options) ConfigureTLSWithEnhanced() (*tls.Config, error)
// 链式 With* 方法：WithTLS / WithPerformance / WithPersistence / WithReconnect /
//   WithSimpleReconnect / WithTimeout / WithCleanSession / WithAuth / WithStorage /
//   WithRedisStorage / WithPayloadEncryption / WithPayloadCodec / WithEnhancedTLS /
//   WithMQTT5(兼容配置，运行时拒绝) / WithEnhancedAuth /
//   WithSharedSubscription / WithUserProperty / WithSessionExpiry

type ConnectProps struct {
    KeepAlive                int            // 秒
    CleanSession             bool
    AutoReconnect            bool
    ConnectTimeout           time.Duration
    InitialReconnectInterval time.Duration
    MaxReconnectInterval     time.Duration   // 退避上限（实际退避由 paho 内部控制）
    BackoffFactor            float64         // 保留字段，不再参与退避计算
    WriteTimeout             time.Duration
    ResumeSubs               bool
    PersistentSession        bool
    MaxRetries               int
    RetryInterval            time.Duration
    RetryBackoff             bool
}

type PerformanceOptions struct {
    WriteBufferSize, ReadBufferSize int
    MessageChanSize uint
    WriteTimeout, ReadTimeout time.Duration
    MaxMessageSize int64
    MaxPendingMessages int
}

type StorageOptions struct {
    Type StoreType            // "memory"/"file"/"redis"
    Path string               // file 用
    Redis *RedisOptions
}
type RedisOptions struct {
    Addr, Username, Password string
    DB int
    KeyPrefix string
    TTL int64                 // 秒
    PoolSize int
}
type TLSConfig struct {
    CAFile, CertFile, KeyFile string
    SkipVerify bool
}
```

---

## Builder

```go
func NewSessionBuilder(name string) *SessionBuilder
func QuickConnect(name, broker string) *SessionBuilder
func SecureConnect(name, broker, caFile string) *SessionBuilder

// SessionBuilder 方法（链式，返回 *SessionBuilder）
Broker(addr) / Brokers(addrs...) / ClientID(id) / Auth(u, p)
TLS(caFile, certFile, keyFile, skipVerify) / PayloadEncryption(key, ...opts) / EnhancedTLS(config) / MQTT5(config 兼容配置入口，当前 runtime Build 会报错)
CleanSession(bool) / KeepAlive(sec) / AutoReconnect() / DisableReconnect()
ReconnectConfig(initialSec, maxSec, backoffFactor) / RetryConfig(maxRetries, retryInterval, backoff)
Timeouts(connectSec, writeSec) / Performance(bufferSizeKB, maxPendingMsgs) / MessageChannelSize(size)
Persistent() / PersistentSession(bool) / FileStorage(path)
RedisStorage(addr) / RedisStorageWithOptions(opts) / RedisAuth(u, p, db)
Subscribe(topic, qos, handler)
Build() (*Options, error) / MustBuild() *Options / Validate() []error / Reset(name)
```

---


## Payload 编解码 / 加密

```go
type PayloadCodec interface {
    Encode(topic string, payload []byte) ([]byte, error)
    Decode(topic string, payload []byte) ([]byte, error)
}

func NewAESGCMPayloadCodec(key []byte, opts ...PayloadCryptoOption) (PayloadCodec, error)
func WithPayloadKeyID(keyID string) PayloadCryptoOption
func (o *Options) WithPayloadCodec(codec PayloadCodec) *Options
func (o *Options) WithPayloadEncryption(key []byte, opts ...PayloadCryptoOption) *Options
func (b *SessionBuilder) PayloadCodec(codec PayloadCodec) *SessionBuilder
func (b *SessionBuilder) PayloadEncryption(key []byte, opts ...PayloadCryptoOption) *SessionBuilder
```

最简单用法：

```go
key := []byte("0123456789abcdef0123456789abcdef") // 推荐 32 字节
opts, err := mqttx.QuickConnect("secure", "localhost:1883").
    PayloadEncryption(key).
    Build()
```

发布自动加密，订阅/Route/Forwarder handler 收到自动解密后的 payload。当前内置算法为 Go 标准库 AES-GCM；topic 为 broker 路由字段，仍保持明文。

事件：Payload 解密失败会丢弃该消息并触发 `payload_decode_failed`。

---

## TLS / EnhancedTLSConfig

```go
func NewEnhancedTLSConfig() *EnhancedTLSConfig
func (c *EnhancedTLSConfig) Clone() *EnhancedTLSConfig

// 链式配置
WithCACert(caFile, format)                       // format: "pem"/"der"
WithClientCert(certFile, keyFile, certFormat, keyFormat)
WithPassword(certPassword, keyPassword)
WithTLSVersion(min, max uint16)                  // 如 tls.VersionTLS12, tls.VersionTLS13
WithCipherSuites(suites []uint16)
WithCurvePreferences(curves []tls.CurveID)
WithAutoReload(autoReload bool, reloadInterval time.Duration)  // 证书热重载（默认 1min 轮询）
WithCertExpireWarning(warning time.Duration)

func (c *EnhancedTLSConfig) BuildTLSConfig() (*tls.Config, error)
func (c *EnhancedTLSConfig) ReloadCertificates() error
func (c *EnhancedTLSConfig) CertExpiry() time.Time
func (c *EnhancedTLSConfig) IsExpiringSoon() bool
func (c *EnhancedTLSConfig) StartCertWatcher(logger, reloadFunc) error   // 一般由 Session 自动调用
func (c *EnhancedTLSConfig) StopCertWatcher()
```

> 客户端证书当前仅支持 PEM 格式（DER/P12 未实现）。

---

## MQTT 5.0 compatibility helpers

当前 Paho v1 后端不支持 MQTT 5 runtime。以下类型/方法保留为源码兼容与配置 helper；带 `Options.MQTT5` 或 `ProtocolVersion=MQTT50` 的 runtime session 会在 `Validate`/`Build` 阶段明确失败，避免静默降级。

```go
const ( MQTT311 = 4; MQTT50 = 5 )
// 完整属性标识符 Prop*（PropUserProperty=38, PropMessageExpiryInterval=2, ...）
// 完整原因码 Reason*（ReasonNotAuthorized=135, ReasonServerUnavailable=136, ...）

func DefaultMQTT5Config() *MQTT5Config
type MQTT5Config struct {
    ProtocolVersion byte
    SessionExpiry time.Duration
    ReceiveMaximum uint16
    MaximumPacketSize uint32
    TopicAliasMaximum uint16
    RequestRespInfo, RequestProblemInfo bool
    AuthMethod string
    AuthData []byte
    EnhancedAuth bool
    SharedSubAvailable bool
    UserProperties map[string]string
}

// 增强认证
func NewMQTT5Auth(method string, data []byte) *MQTT5Auth
func (a *MQTT5Auth) WithProperty(key, value string) *MQTT5Auth

// Options 链式（配置 helper；不能用于当前 runtime session）
WithMQTT5(config) / WithEnhancedAuth(auth) / WithSharedSubscription(enable, prefix)
WithUserProperty(key, value) / WithSessionExpiry(expiry)

// 共享订阅（Session）
SubscribeShared(group, topic, handler, qos) error   // 注意参数顺序：handler 在 qos 前
UnsubscribeShared(group, topic) error
```

---

## 错误处理

```go
// 预定义错误变量
ErrSessionNotFound / ErrSessionExists / ErrSessionClosed / ErrManagerClosed
ErrNotConnected / ErrTimeout / ErrInvalidOptions / ErrInvalidBroker
ErrInvalidClientID / ErrInvalidTopic / ErrInvalidPayload / ErrQoSNotSupported
ErrSubscribeFailed / ErrUnsubscribeFailed / ErrPublishFailed / ErrCircuitOpen
ErrStorageFailure / ErrInvalidConfig / ErrConnectionRefused / ErrAuthenticationFailed

// 结构化错误
type MQTTXError struct {
    Type, Severity, Code, Message, Session, Topic string / ...
    Timestamp time.Time
    Context map[string]any
    Cause error
}
func (e *MQTTXError) Error() string
func (e *MQTTXError) Unwrap() error           // 支持 errors.Is/As
func (e *MQTT5Error) Is(target error) bool
func (e *MQTTXError) WithContext(k, v) / WithSession(s) / WithTopic(t) *MQTTXError
func (e *MQTTXError) IsCritical() / IsRecoverable() bool

// 构造
NewError(type, severity, message)
NewConnectionError(message, cause) / NewConfigError(message, cause)
NewPublishError(topic, cause) / NewSubscribeError(topic, cause)
NewForwarderError(message, cause) / NewCircuitOpenError(operation, session)

// 判断
IsTemporary(err) bool   // 连接类且非 Critical
IsTimeout(err) bool
GetErrorCode(err) / GetErrorType(err) / GetErrorSeverity(err)

// 错误类别（熔断器分类）
CategoryConnection / CategorySubscription / CategoryPublish / CategoryAuthentication / CategoryInternal
```

---

## 事件系统

```go
type Event struct {
    Type, Session string
    Data interface{}
    Timestamp time.Time
}

// 事件类型常量
EventSessionConnecting / EventSessionConnected / EventSessionDisconnected
EventSessionReconnecting / EventSessionReady
EventSessionAdded / EventSessionRemoved / EventSessionForceDisconnected
EventStateChanged
// 熔断/恢复内部事件："circuit_open" / "error_retry_suggested" / "error_notification"

func (m *Manager) OnEvent(eventType string, handler func(event Event)) func()  // 返回取消订阅函数
```

> 事件派发是**同步**的：handler 阻塞会拖慢触发方（如连接回调）。慢处理请在 handler 内部 `go` 出去。单个 handler panic 会被安全捕获，不会击穿。

---

## 指标 / Prometheus

```go
// Manager 级
m.Metrics()  // map[string]any：active_sessions/total_messages/total_bytes/error_count/
             //   reconnect_count/disconnect_count/last_*/latency

// Session 级
sess.Metrics()  // messages_sent/messages_received/bytes_sent/bytes_received/
                //   errors/reconnects/last_message/last_error

// 延迟统计（按操作类型采样）
m.Metrics()["latency"]  // map[component]map：count/average/min/max/p50/p90/p95/p99/last
// component 如：session_connect/session_publish/session_subscribe/session_unsubscribe/
//   session_reconnect/manager_publish/manager_subscribe/manager_disconnect/forwarder_forward

// Prometheus 导出
func NewPrometheusExporter(prefix string, opts ...PrometheusExporterOption) *PrometheusExporter
func WithLabels(labels map[string]string) PrometheusExporterOption
func (e *PrometheusExporter) Export(metrics map[string]interface{}) string
func (e *PrometheusExporter) ExportWithSession(sessionName string, metrics map[string]interface{}) string

// JSON 导出
func NewJSONExporter(pretty bool) *JSONExporter
func (e *JSONExporter) Export(metrics map[string]interface{}) (string, error)
```

---

## 存储

```go
type SessionStore interface {
    SaveState(sessionName string, state *SessionState) error
    LoadState(sessionName string) (*SessionState, error)
    DeleteState(sessionName string) error
}

func NewMemoryStore() *MemoryStore
func NewFileStore(directory string) (*FileStore, error)   // 原子写 + 路径 sanitize
func NewRedisStore(client RedisClient, opts *RedisStoreOptions) *RedisStore

// FileStore/MemoryStore 实现都实现了 io.Closer（Close 释放资源）
```

> 持久化范围：仅订阅列表与会话元信息。QoS 离线消息可靠性靠 broker `CleanSession=false` + Paho Store。

---

## 健康检查

```go
type HealthStatus string  // "healthy" / "degraded" / "unhealthy"

func (m *Manager) HealthCheck(ctx context.Context) (*ManagerHealthReport, error)
type ManagerHealthReport struct {
    CheckedAt time.Time
    OverallStatus HealthStatus
    SessionDetails map[string]HealthStatusDetail
    Metrics map[string]interface{}
}
type HealthStatusDetail struct {
    Status HealthStatus
    StatusCode uint32
    LastError, LastSeen time.Time
    ErrorCount uint64
    Reason string
}
```

---

## 过滤器 / 转换器

核心接口（详见 `filter.go` / `transformer.go`）：

```go
type MessageFilter interface {
    Match(message *Message) bool
    Description() string
}
type MessageTransformer interface {
    Transform(message *Message) (*Message, error)
}

// 过滤器：NewTopicFilter(pattern, isRegex) / NewPayloadFilter(pattern, isRegex)
//        NewAndFilter(...) / NewOrFilter(...) / NewRateLimitFilter(max, window)
//        NewDeduplicationFilter(ttl, limit) / NewTimeWindowFilter(start, end)
// 转换器：见 transformer.go（TopicRewrite / Payload / JSONPath / Composite 等）
```

---

## 常量

```go
// 默认值
DefaultKeepAlive=60  DefaultConnectTimeout=30s
DefaultInitialReconnectInterval=2s  DefaultMaxReconnectInterval=120s  DefaultBackoffFactor=1.5
DefaultWriteTimeout=30s  DefaultMessageChanSize=100
DefaultMaxMessageSize=32KB  DefaultMaxPendingMessages=1000
DefaultMaxRetries=3  DefaultRetryInterval=500ms
MaxMessageSizeLimit=256MB  MaxTopicLength=65535  MaxRetryInterval=10s

// 会话状态（SessionStatus）
StatusDisconnected=0  StatusConnecting=1  StatusConnected=2  StatusReconnecting=3  StatusClosed=4
```
