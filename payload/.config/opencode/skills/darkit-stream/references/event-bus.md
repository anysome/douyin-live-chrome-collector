# Event Bus — Detailed Reference

## Overview

The `EventBus` provides event distribution within the stream framework. It decouples event producers (sessions, health tracker, manager) from consumers (monitors, alerting, logging).

## Creating an EventBus

```go
bus := stream.NewEventBus(stream.EventBusConfig{
    QueueSize:        512,                            // Per-subscriber queue capacity
    Policy:           stream.EventBackpressureDropOldest, // Queue full strategy
    DispatchMode:     stream.EventDispatchAsync,       // sync or async
    HandlerTimeout:   5 * time.Second,                 // sync mode timeout
    AsyncConcurrency: 32,                              // Async mode goroutine pool size
})
defer bus.Close()
```

### Configuration Options

| Field | Type | Default | Description |
|---|---|---|---|
| `QueueSize` | `int` | 512 | Maximum queued events per subscriber before backpressure policy kicks in |
| `Policy` | `EventBackpressurePolicy` | `DropOldest` | What to do when subscriber queue is full |
| `DispatchMode` | `EventDispatchMode` | `EventDispatchSync` | How handlers are invoked |
| `HandlerTimeout` | `time.Duration` | 5s | Max time for a sync handler before timeout |
| `AsyncConcurrency` | `int` | 32 | Max goroutines for async dispatch |

### Backpressure Policies

| Policy | Behavior |
|---|---|
| `EventBackpressureDropOldest` | Drop the oldest event in the queue (default) |
| `EventBackpressureDropNewest` | Drop the incoming event |
| `EventBackpressureBlock` | Block the publisher until queue has space |

**Recommendation:** Use `DropOldest` in production. Blocking can cause cascading delays in the media pipeline. Dropping events is acceptable because the event bus is for observability, not for critical data flow.

### Dispatch Modes

| Mode | Behavior | Use When |
|---|---|---|
| `EventDispatchSync` | Handler runs on publisher's goroutine | Default; simplest; handlers must be fast |
| `EventDispatchAsync` | Handler runs on goroutine pool | Handlers are slow (I/O, network calls); need isolation |

**Important:** Sync mode means a slow handler will block the media pipeline. Only use sync mode if all handlers are fast (in-memory operations, logging). If any handler does I/O (HTTP calls, database writes), use async mode.

## All Event Types

| Event Constant | Type String | Trigger | Key Fields |
|---|---|---|---|
| `EventStart` | `"start"` | Session started successfully | `SessionID` |
| `EventStop` | `"stop"` | Session stopped (normal) | `SessionID`, `Message` |
| `EventError` | `"error"` | Session encountered error | `SessionID`, `Message` |
| `EventNoFramesTimeout` | `"no_frames_timeout"` | No frames received within timeout | `SessionID` |
| `EventReconnect` | `"reconnect"` | Session reconnecting after failure | `SessionID` |
| `EventRecovered` | `"recovered"` | Session recovered after reconnection | `SessionID` |
| `EventHealthScore` | `"health_score"` | Health score computed | `SessionID` |
| `EventRebuild` | `"rebuild"` | Session rebuilding with new config | `SessionID` |
| `EventBackpressure` | `"backpressure"` | Backpressure detected | `SessionID`, `Message` |
| `EventDegradedMode` | `"degraded_mode"` | Session operating in degraded mode | `SessionID` |
| `EventEngineLifecycle` | `"engine_lifecycle"` | Engine state change | `Message` |

### Event Struct

```go
type Event struct {
    Type      string    // Event type constant
    SessionID string    // Affected session ID (empty for global events)
    Message   string    // Human-readable description
    Timestamp time.Time // When the event occurred
    Payload   any       // Optional extra data (type-specific)
}
```

## Subscribing to Events

### Function Handler

```go
bus.Subscribe("my-handler", stream.EventHandlerFunc(func(e stream.Event) {
    log.Printf("[%s] session=%s msg=%s", e.Type, e.SessionID, e.Message)
}))
```

### Interface Handler

```go
type AlertHandler struct{}

func (h *AlertHandler) Handle(e stream.Event) {
    if e.Type == stream.EventError || e.Type == stream.EventNoFramesTimeout {
        sendAlert(e.SessionID, e.Message)
    }
}

bus.Subscribe("alert-handler", &AlertHandler{})
```

### Unsubscribing

```go
bus.Unsubscribe("my-handler")
```

### Multiple Subscribers

Multiple subscribers with different names receive the same events independently:

```go
bus.Subscribe("logger", loggerHandler)
bus.Subscribe("metrics", metricsHandler)
bus.Subscribe("alerts", alertHandler)
// All three receive every published event
```

## Publishing Events

```go
bus.Publish(stream.Event{
    Type:      stream.EventStart,
    SessionID: "cam-01",
    Message:   "session started",
})
```

**Note:** The Manager and Session publish events automatically. You typically only publish custom events for application-level notifications.

## Handler Patterns

### Pattern 1: Filtering by Event Type

```go
bus.Subscribe("error-monitor", stream.EventHandlerFunc(func(e stream.Event) {
    switch e.Type {
    case stream.EventError:
        log.Printf("ERROR: %s — %s", e.SessionID, e.Message)
    case stream.EventNoFramesTimeout:
        log.Printf("TIMEOUT: %s — no frames", e.SessionID)
    }
}))
```

### Pattern 2: Session-Specific Handler

```go
targetSession := "cam-01"
bus.Subscribe("cam-01-monitor", stream.EventHandlerFunc(func(e stream.Event) {
    if e.SessionID != targetSession {
        return // ignore events from other sessions
    }
    log.Printf("[cam-01] %s: %s", e.Type, e.Message)
}))
```

### Pattern 3: Metrics Collection

```go
bus.Subscribe("metrics-collector", stream.EventHandlerFunc(func(e stream.Event) {
    metrics.IncCounter("stream_events_total", 1, map[string]string{
        "type":  e.Type,
        "session": e.SessionID,
    })
}))
```

### Pattern 4: Async I/O Handler (requires async dispatch mode)

```go
bus.Subscribe("webhook", stream.EventHandlerFunc(func(e stream.Event) {
    if e.Type == stream.EventError {
        go func() {
            // Safe because we're in async mode
            resp, err := http.Post(webhookURL, "application/json", eventJSON(e))
            if err != nil {
                log.Printf("webhook failed: %v", err)
            }
            resp.Body.Close()
        }()
    }
}))
```

### Pattern 5: Debounced Health Alerts

```go
var lastHealthAlert time.Time
bus.Subscribe("health-alert", stream.EventHandlerFunc(func(e stream.Event) {
    if e.Type != stream.EventHealthScore {
        return
    }
    // Debounce: only alert every 30 seconds
    if time.Since(lastHealthAlert) < 30*time.Second {
        return
    }
    lastHealthAlert = time.Now()
    // Process health score alert...
}))
```

## Event Bus Stats

```go
stats := bus.Stats()
// stats.Published  — total events published
// stats.Dispatched — total events dispatched to handlers
// stats.Dropped    — events dropped due to backpressure
// stats.Panics     — handler panics recovered by the bus
```

Monitor `stats.Dropped` — if it's increasing, either:
1. Increase `QueueSize`
2. Speed up handlers (use async mode for slow handlers)
3. Switch to `DropNewest` policy if old events are more important

## Recovery Event Delay

`EventRecovered` is **intentionally delayed**. It fires only after `RecoverAfter` consecutive successful frames (configured in `ReconnectPolicy`). This prevents premature recovery alerts.

```
Failure → Reconnect attempt 1 → fail → Reconnect attempt 2 → success
  → frame OK → frame OK → [RecoverAfter=2] → EventRecovered
```

## Error Recovery in Handlers

The EventBus recovers from handler panics to prevent cascade failures:

```go
// If a handler panics, the bus logs the panic and continues
// dispatching to other handlers. The panicking handler's goroutine
// is recovered, and subsequent events are still delivered.
```

For async mode, each handler execution runs in its own goroutine with panic recovery.

## Common Mistakes

1. **Blocking in sync handlers** — use async mode for I/O operations
2. **Not unsubscribing** — leaked subscribers accumulate events and memory
3. **Ignoring dropped events** — monitor `stats.Dropped` in production
4. **Using the bus for data flow** — the event bus is for notifications, not for passing media data
5. **Setting QueueSize too small** — bursty event patterns (e.g., mass reconnection) can overflow small queues
