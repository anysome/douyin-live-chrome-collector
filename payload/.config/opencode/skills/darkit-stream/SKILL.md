---
name: darkit-stream
description: "Production-grade Go streaming framework for industrial video detection systems. Provides RTSP/RTMP/SRT stream processing with automatic profile selection via probe→score→fallback chain, built-in preset templates (archive, push, transcode, AI inspection), four-level config merging (system, preset, auto, explicit), GStreamer integration with multi-vendor hardware acceleration (NVIDIA NVENC, Intel QSV/VAAPI, AMD AMF, Rockchip MPP, V4L2), session lifecycle management with health scoring (0-100 three-dimensional breakdown), event bus with sync/async/timeout dispatch, Prometheus-compatible metrics, governance (auth, audit, checkpoint recovery), and a simplified VideoUnit facade for H.264→RTMP/RTSP(push) pipelines. Supports dual build modes: default (pure Go control plane) and `-tags gogst` (full media processing via go-gst). Import path: `cnb.cool/svn/stream`."
license: MIT
user-invocable: true
disable-model-invocation: false
---

# darkit-stream — Stream Processing Framework

## What is stream?

`cnb.cool/svn/stream` is a high-performance, event-driven stream processing framework designed for industrial video inspection systems. It abstracts the full media pipeline lifecycle — from source probing through profile selection, config merging, session management, health monitoring, and hardware-accelerated transcoding — behind a stable Go API with optional GStreamer integration (`-tags gogst`).

Key design principles: **zero-config startup** (auto-probe + intelligent presets), **production readiness** (health scoring, event sourcing, metrics export, governance), **hardware transparency** (multi-vendor HW accel with deterministic fallback), and **dual build modes** (pure-Go control plane or full CGO/GStreamer media).

## Import Path

```go
import "cnb.cool/svn/stream"
```

Go 1.25.0+. Optional: GStreamer 1.28.1+ with `-tags gogst`.

## Core API Reference

### Manager — Session Lifecycle Orchestrator

```go
// NewManager creates a stream manager. At least one of engine/source must be non-nil.
manager := stream.NewManager(engine, source, sink)
defer manager.Close()

// Governance hooks
manager.SetAuthorizer(stream.NewRuleAuthorizer())
manager.SetAuditor(stream.NewMemoryAuditor(4096))
manager.SetCheckpointStore(stream.NewMemoryCheckpointStore())
manager.SetMaxSessions(2048)

// Session lifecycle
session, err := manager.StartSession(ctx, spec)
err = manager.StopSession("camera-01")
err = manager.RebuildSession(ctx, newSpec)
err = manager.UpdateCompositeLayout(ctx, "camera-01", compositeSpec)
recovered, err := manager.RecoverSessions(ctx)

// Queries
session, ok := manager.GetSession("camera-01")
stats := manager.Snapshot()
events := manager.EventBus()
metrics := manager.Metrics()
```

### SessionSpec — Full Session Configuration

```go
spec := stream.SessionSpec{
    ID:       "camera-01",
    Pipeline: stream.PipelineSpec{
        Pull: stream.SourceSpec{ID: "src-0", Type: stream.SourceTypeRTSP, URI: "rtsp://..."},
        Transcode: stream.TranscodeSpec{
            VideoCodec: "h264", AudioCodec: "aac", Bitrate: 4000,
            Width: 1920, Height: 1080, GOP: 60, HardwareAccel: "auto",
        },
        Decode:    stream.DecodeSpec{LowLatency: true, ThreadCount: 4},
        Broadcast: stream.BroadcastSpec{QueueSize: 32, DropPolicy: stream.DropPolicyKeyframeAware},
        Composite: stream.CompositeSpec{Enabled: true, Mode: stream.CompositeModePIP},
    },
    Sinks:     []stream.SinkSpec{{ID: "out-0", Type: stream.SinkTypeRTMP, URI: "rtmp://..."}},
    Fusion:    stream.FusionSpec{Enabled: true, FanOut: []stream.FanOutSpec{
        {ID: "fanout-0", Input: "src-0", Outputs: []string{"out-0"}},
    }},
    Reconnect: stream.ReconnectPolicy{Enabled: true, MaxRetries: 5, BaseBackoff: time.Second, MaxBackoff: 30*time.Second, RecoverAfter: 2},
    Health:    stream.HealthConfig{NoFramesTimeout: 15*time.Second, SampleWindow: 30*time.Second},
    Runtime:   stream.RuntimeHints{HWAccel: "auto", EnableZeroCopy: true},
}
spec = spec.Normalize()  // Fill defaults (value receiver — must capture return)
err := spec.Validate()   // Validate ranges and invariants
```

### Session — Single Stream Processing Unit

```go
// Start the session processing loop (auto-reconnects per ReconnectPolicy)
err := session.Start(ctx)

// Stop and release resources
err = session.Stop()

// Hot-rebuild with new configuration (reverts on failure)
err := session.Rebuild(ctx, newSpec)

// Subscribe to frame stream
subID, frameCh := session.Subscribe(stream.SubscribeOptions{
    BufferSize:   32,
    DropPolicy:   stream.DropPolicyKeyframeAware,
    KeyFrameOnly: false,
    SampleInterval: 1,
    VideoOnly:    false,
})
// Consume frames
for f := range frameCh {
    fmt.Printf("video=%v keyframe=%v pts=%v\n", f.IsVideo(), f.IsKeyFrame, f.PTS)
}
session.Unsubscribe(subID)

// Statistics and health
stats := session.Stats()                        // SessionStats
healthState, window := session.HealthSnapshot() // HealthState + HealthWindowSnapshot
specSnap := session.SpecSnapshot()
```

### Frame — Media Data Unit

```go
type Frame struct {
    SessionID, SourceID  string
    Type                MediaType    // "video" | "audio"
    PTS, DTS            time.Duration
    Timestamp           time.Time
    IsKeyFrame          bool
    Width, Height       int
    EncodedBytes        int
    Payload             []byte
    Metadata            map[string]string
}
f.IsVideo()  // bool
f.IsAudio()  // bool
clone := f.Clone()  // deep copy
```

### OneCallAPI — Single-Call Interface (Recommended Entry Point)

```go
api := stream.NewOneCallAPI(manager, stream.OneCallConfig{})
defer api.Close()

// Pre-flight check
readiness := api.CheckStartupReadiness(stream.OneCallRequest{
    ID: "cam-01", URI: "rtsp://...", SourceType: stream.SourceTypeRTSP,
})
if !readiness.Ready {
    for _, check := range readiness.Checks {
        if check.Status == stream.StartupCheckFailed {
            log.Fatal(check.Message)
        }
    }
}

// One-call start: probe → select → merge → create
result := api.StartSession(stream.OneCallRequest{
    ID:         "cam-01",
    URI:        "rtsp://192.168.1.100/stream",
    SourceType: stream.SourceTypeRTSP,
    Preset:     stream.PresetStorageArchiveH265Compact,
    Constraints: stream.ProfileConstraint{StorageMode: "archive", LatencyMode: "normal"},
    Hardware:   stream.HardwareHint{Strategy: stream.HardwareStrategyAuto, Vendor: "nvidia"},
    Overrides:  map[string]any{"pipeline.transcode.bitrate": 2000},
})
if result.Error != nil {
    log.Fatalf("%s/%s: %v", result.ErrorStage, result.ErrorReason, result.Error)
}

// Rich result metadata
fmt.Println(result.SelectedProfile, result.SelectedPreset, result.FallbackStage)
fmt.Println(result.SelectionRationale)     // []string — why this profile was chosen
fmt.Println(result.CapabilitySnapshot)     // CapabilitySnapshot — HW capability snapshot
fmt.Println(result.MergeExplanation)       // map[string]MergeSource — which layer set each key

// Stop
api.StopSession("cam-01")

// Rebuild (ensure + rebuild semantics)
api.RebuildSession(ctx, stream.OneCallRequest{ID: "cam-01", URI: newURI, SourceType: stream.SourceTypeRTSP})

// Hardware diagnostics
diag := api.DiagnoseHardware(ctx, stream.HardwareHint{Strategy: stream.HardwareStrategyAuto}, stream.ProfileConstraint{})
fmt.Printf("build=%s confidence=%s\n", diag.Snapshot.BuildMode, diag.Snapshot.Confidence)

// Diagnostics / configuration setters
api.SetProber(customProber)
api.SetSelector(customSelector)
api.SetMerger(customMerger)
api.SetHardwareProbe(customProbe)
api.SetHardwareRegistry(customRegistry)
api.SetDefaultPreset(stream.PresetTranscodeStandardH264AAC)
```

### ProfileSelector — Auto Configuration Selection

```go
selector := stream.NewProfileSelector(metrics, events)

candidate, err := selector.SelectProfile(ctx, &stream.ProbeResult{
    VideoCodec: "h264", Width: 1920, Height: 1080, FPS: 30.0,
    SourceType: stream.SourceTypeRTSP, IsLive: true,
}, stream.ProfileConstraint{StorageMode: "live", LatencyMode: "low"})
// candidate.ID, candidate.Score, candidate.FallbackStage, candidate.Rationale

// Fallback chain selection
candidate, chain, err := selector.SelectWithFallback(ctx, probeResult, constraint)

// Registry operations
selector.RegisterProfile(customProfile)
selector.GetProfile("h264-standard")
selector.ListProfiles()
selector.RegisterCodec(customCodec)
selector.GetCodec("h264")
selector.GetPresetCatalog()
```

### ConfigMerger — Four-Level Config Merging

```go
merger := stream.NewConfigMerger()

spec := merger.MergeConfig(stream.MergePrecedence{
    System:   map[string]any{"pipeline.broadcast.queue_size": 32},
    Preset:   map[string]any{"pipeline.transcode.video_codec": "h265"},
    Auto:     map[string]any{"pipeline.transcode.width": 1920},
    Explicit: map[string]any{"pipeline.transcode.bitrate": 2000},  // highest priority
})

explanation := merger.ExplainMerge(prec)
// explanation["pipeline.transcode.bitrate"] == stream.MergeSourceExplicit

spec = merger.MergeWithPreset(presetDef, autoOverrides, explicitOverrides)
```

### EventBus — Event Distribution

```go
bus := stream.NewEventBus(stream.EventBusConfig{
    QueueSize:       512,
    Policy:          stream.EventBackpressureDropOldest,
    DispatchMode:    stream.EventDispatchAsync,  // sync | async
    HandlerTimeout:  5 * time.Second,            // sync mode timeout
    AsyncConcurrency: 32,
})
defer bus.Close()

bus.Subscribe("monitor", stream.EventHandlerFunc(func(e stream.Event) {
    fmt.Printf("[%s] %s: %s\n", e.Type, e.SessionID, e.Message)
}))
bus.Unsubscribe("monitor")

bus.Publish(stream.Event{Type: stream.EventStart, SessionID: "cam-01", Message: "started"})
stats := bus.Stats() // EventBusStats{Published, Dispatched, Dropped, Panics}
```

Event types: `EventStart`, `EventStop`, `EventError`, `EventNoFramesTimeout`, `EventReconnect`, `EventRecovered`, `EventHealthScore`, `EventRebuild`, `EventBackpressure`, `EventDegradedMode`, `EventEngineLifecycle`.

### Metrics — Prometheus-Compatible Collection

```go
m := stream.NewMetrics()
m.SetMaxSeries(50000)

m.IncCounter("stream_frames_in_total", 1, map[string]string{"session": "cam-01"})
m.SetGauge("stream_health_score", 85.0, map[string]string{"session": "cam-01"})
m.PruneByLabel("session", "cam-01")

snap := m.Snapshot()              // MetricsSnapshot{Counters, Gauges, DroppedSeries}
text := m.ExportPrometheusText()  // Prometheus exposition format
```

### HealthTracker — Three-Dimensional Health Scoring (0-100)

```go
tracker := stream.NewHealthTracker(stream.HealthConfig{
    NoFramesTimeout: 15 * time.Second,
    SampleWindow:    30 * time.Second,
    HealthScoreInterval: 10 * time.Second,
    KeyframeTimeout: 10 * time.Second,
    FailThreshold:   3,
    RecoveryThreshold: 2,
})

state := tracker.Update(stream.HealthInputs{
    CurrentBitrate:  3800, ExpectedBitrate: 4000,  // kbps
    CurrentFPS:      29.5, DroppedFrames: 2, TotalFrames: 1000,
    LastKeyframeAt:  time.Now(),
    RecentErrorCount: 0, EngineBackpressure: 0,
}, true) // checkOK
// state.Score, state.Breakdown.AvailabilityScore/QualityScore/SaturationScore
// state.Connectivity: "healthy" | "degraded" | "unhealthy" | "unknown"

tracker.SetConfig(newConfig)
state = tracker.State()
```

### VideoUnit — Simplified Video Processing Facade

```go
// Validate a request (works in both build modes)
result := stream.ValidateVideoUnitRequest(ctx, stream.VideoUnitRequest{
    EncodeType: stream.VideoUnitEncodeH264,
    OutputType: stream.VideoUnitOutputRTMP,
    OutputURI:  "rtmp://media/live/stream",
    RTSPURL:    "rtsp://camera/live",
    TaskID:     "task-1",
    WithAudio:  stream.VideoUnitAudioVideoOnly,
    Width: 1280, Height: 720, FPS: 25, LatencyMS: 200,
})
if !result.Accepted { panic(result.ErrorCode) }

// Start (requires -tags gogst)
unit, result, err := stream.StartVideoUnit(ctx, stream.VideoUnitRequest{...})
defer unit.Stop()

// Source/Sink factories wrapping VideoUnit capabilities
source := stream.NewVideoUnitSource(stream.VideoUnitRequest{EncodeType: stream.VideoUnitEncodeH264, ...})
sink := stream.NewVideoUnitSink(stream.VideoUnitRequest{OutputType: stream.VideoUnitOutputRTMP, OutputURI: "rtmp://...", ...})
```

### MediaProber — Source Probing

```go
// HybridProber: GStreamer first, heuristic fallback
prober := stream.NewHybridProber()
result, err := prober.Probe(ctx, stream.ProbeInput{
    URI: "rtsp://...", SourceType: stream.SourceTypeRTSP,
    Timeout: 10 * time.Second, FastProbe: true,
})
// result.VideoCodec, Width, Height, FPS, Bitrate, IsLive, Duration, ...

// ProbeResultBuilder for test/mocking
probe := stream.NewProbeResultBuilder().
    WithURI("rtsp://...").WithSourceType(stream.SourceTypeRTSP).
    WithVideo("h264", "high", 1920, 1080, 30.0).
    WithAudio("aac", 48000, 2).Build()
```

### Governance Interfaces

```go
// Authorizer
type Authorizer interface {
    Authorize(ctx context.Context, req AuthorizationRequest) error
}
authorizer := stream.NewRuleAuthorizer()
authorizer.DenySessionID("blocked-cam")

// Auditor
type Auditor interface {
    Record(ctx context.Context, evt AuditEvent)
}
auditor := stream.NewMemoryAuditor(4096)
snap := auditor.Snapshot() // []AuditEvent

// CheckpointStore
type CheckpointStore interface {
    SaveSessionSpec(ctx context.Context, spec SessionSpec) error
    DeleteSessionSpec(ctx context.Context, sessionID string) error
    ListSessionSpecs(ctx context.Context) ([]SessionSpec, error)
}
store := stream.NewMemoryCheckpointStore()
```

### Source / Sink Interfaces

```go
// Implement Source for custom input
type MySource struct{}
func (s *MySource) Open(ctx context.Context, spec stream.SourceSpec) (stream.SourceSession, error) { ... }

// SessionAwareSource receives full SessionSpec
type MyAwareSource struct{}
func (s *MyAwareSource) OpenSession(ctx context.Context, spec stream.SessionSpec) (stream.SourceSession, error) { ... }

type MySourceSession struct{}
func (ss *MySourceSession) ReadFrame(ctx context.Context) (*stream.Frame, error) { ... }
func (ss *MySourceSession) Close() error { ... }

// Implement Sink for custom output (symmetric pattern)
```

## Built-in Preset Templates

| Preset ID | Category | Description |
|-----------|----------|-------------|
| `storage.archive.copy_prefer` | Storage | Copy mode, no transcoding |
| `storage.archive.h265_compact` | Storage | H.265 compression, high ratio |
| `push.rtmp.low_latency` | Push | RTMP push, ultrafast, 5s timeout |
| `push.srt.robust` | Push | SRT push, robust, 20 retries |
| `push.cloud.h265_uplink_economy` | Push | H.265 economy, ≤1200kbps |
| `push.cloud.h265_uplink_balanced` | Push | H.265 balanced, ≤1800kbps |
| `push.cloud.h265_dualstream_main_sub` | Push | H.265 main+sub dual-stream |
| `transcode.standard.h264_aac` | Transcode | H.264+AAC, max compatibility |
| `inspection.ai_realtime` | Inspection | Real-time AI, 2s timeout, audio dropped |

## Hardware Acceleration

| Vendor | Accelerators | Encoder Elements |
|--------|-------------|-----------------|
| NVIDIA | nvenc | nvh264enc, nvh265enc |
| Intel | qsv, vaapi | qsvh264enc, vaapih264enc |
| AMD | amf, vaapi | amfh264enc, vaapih264enc |
| Rockchip | mpp, v4l2 | mpph264enc, v4l2h264enc |
| Generic | vaapi, v4l2 | vaapih264enc, v4l2h264enc |

```go
diag := api.DiagnoseHardware(ctx, stream.HardwareHint{
    Strategy: stream.HardwareStrategyPrefer, Vendor: "nvidia",
}, stream.ProfileConstraint{})
```

## Runtime Topology Boundaries

| Runtime | Supported | Rejected |
|---------|-----------|----------|
| **source runtime** (source, no engine) | Pipeline.Pull + Sinks + Fusion.FanOut | Pipeline.Composite |
| **engine runtime** (engine) | Pipeline.Pull + subscribers + Pipeline.Composite | Sinks, Fusion.FanOut |
| **VideoUnit runtime** (`-tags gogst`) | H.264→RTMP/RTSP(push) | H.265 (capability-gated) |

## Error Handling

```go
// Sentinel errors
stream.ErrSessionClosed
stream.ErrSessionAlreadyExists
stream.ErrEngineUnsupported
stream.ErrUnsupportedTopology
stream.ErrOneCallContractInvalid
stream.ErrOneCallRuntimeNotReady
stream.ErrUnauthorized

// VideoUnitError — chain-safe with errors.As
var vuErr *stream.VideoUnitError
if errors.As(err, &vuErr) {
    fmt.Printf("code=%s next=%s cause=%v\n", vuErr.Code, vuErr.NextAction, vuErr.Cause)
}

// OneCallResult stable error fields
result.ErrorStage   // OneCallStageContract|Readiness|Probe|Select|Hardware|Merge|Validate|Create
result.ErrorReason  // OneCallReasonContractInvalid|RuntimeMissingDependency|UnsupportedTopology|...
result.NextAction   // human-readable recovery suggestion
```

## Best Practices

1. **Always call `CheckStartupReadiness`** before `StartSession` — it catches missing engine/source early with stable reason codes.
2. **Use `Normalize()` before `Validate()`** — `Normalize()` fills defaults and must be captured (value receiver).
3. **Set `SetMaxSessions` and `SetMaxSeries`** in production to prevent unbounded growth.
4. **Call `PruneByLabel("session", id)`** when recycling sessions to avoid metric series explosion.
5. **Use `HealthSnapshot()`** for real-time health data (uses sliding window) rather than raw `Stats()` counters.
6. **`EventBus` defaults to sync dispatch** — enable `EventDispatchAsync` only if you need handler isolation.
7. **Recovery events are delayed** — `EventRecovered` fires only after `RecoverAfter` consecutive successful frames.
8. **Same-ID, different-spec `StartSession`** returns `ErrSessionAlreadyExists` — use `RebuildSession` for config changes.
9. **`Manager.Close()` preserves checkpoints** for `RecoverSessions()`; explicit `StopSession()` deletes them.
10. **`nogst` build**: `NewGoGSTEngine()` returns a stub; `DiagnoseHardware()` returns advisory-only snapshots.

## Bundled Resources

The following resource files are available for reference. Read them when the user's task matches the described scenario.

### Code Templates (assets/)
- `assets/session-manager.go.tmpl` — Use when scaffolding a stream processing application. Complete Manager setup with governance (auth, audit, checkpoint), event subscription, session lifecycle (start/stop/monitor health), and metrics configuration.
- `assets/onecall-api.go.tmpl` — Use when building with the OneCallAPI recommended entry point. Full workflow: `CheckStartupReadiness` → `StartSession` with preset selection → `DiagnoseHardware` → health monitoring → `RebuildSession`.
- `assets/videounit.go.tmpl` — Use when building a simplified H.264→RTMP/RTSP(push) pipeline. Demonstrates `ValidateVideoUnitRequest`, `StartVideoUnit`, and `NewVideoUnitSource`/`NewVideoUnitSink` factory patterns.
- `assets/health-tracker.go.tmpl` — Use when integrating custom health monitoring. Standalone HealthTracker demo with `Update()`, three-dimensional breakdown inspection, degradation simulation, and runtime reconfiguration.

### Reference Documentation (references/)
- `references/presets-catalog.md` — Read when the user asks about which preset to use. Complete catalog with all preset IDs, detailed parameter tables, selection criteria, fallback chain logic, and custom preset registration.
- `references/hardware-accel.md` — Read when the user asks about hardware acceleration. Vendor-specific details (NVIDIA nvenc, Intel qsv/vaapi, AMD amf, Rockchip mpp), requirements, environment variables, diagnostic workflow, concurrent stream limits, memory requirements, and `nogst` build mode.
- `references/event-bus.md` — Read when the user asks about event handling. Complete event bus reference: all 11 event types with trigger conditions, backpressure policies, sync vs async dispatch tradeoffs, handler patterns (filtering, session-specific, metrics, debouncing), and stats monitoring.
