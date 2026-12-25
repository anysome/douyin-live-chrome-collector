# Preset Catalog — Detailed Reference

## Overview

Presets are pre-configured `SessionSpec` templates that encapsulate best-practice pipeline configurations for common use cases. They serve as the "auto" layer in the four-level config merging system: `System < Preset < Auto < Explicit`.

## Preset Selection

Presets are selected either explicitly via `OneCallRequest.Preset` or automatically by the `ProfileSelector` based on `ProfileConstraint` and `ProbeResult`.

## Complete Preset Catalog

### Storage Category

#### `storage.archive.copy_prefer`

**Use case:** Long-term archiving without transcoding (lowest CPU usage).

| Parameter | Value | Rationale |
|---|---|---|
| Transcode.VideoCodec | passthrough | No re-encoding — copy codec |
| Transcode.AudioCodec | passthrough | No audio re-encoding |
| Transcode.Bitrate | source bitrate | Matches source |
| Transcode.HardwareAccel | none | Not needed |
| Decode.LowLatency | false | Latency doesn't matter for storage |
| Decode.ThreadCount | 2 | Minimal threads |
| Broadcast.QueueSize | 64 | Larger buffer for burst writing |
| Broadcast.DropPolicy | DropPolicyNone | Don't drop frames |
| Reconnect.MaxRetries | 10 | Persistent storage — retry aggressively |
| Health.NoFramesTimeout | 60s | Tolerate source interruptions |

**Selection criteria:** `StorageMode == "archive"`, no transcoding needed, source codec already archival quality.

#### `storage.archive.h265_compact`

**Use case:** Storage with H.265 compression for space-constrained environments.

| Parameter | Value | Rationale |
|---|---|---|
| Transcode.VideoCodec | h265 | High compression ratio |
| Transcode.AudioCodec | aac | Universal audio format |
| Transcode.Bitrate | 1500 | Compact but reasonable quality |
| Transcode.Width | 1280 | 720p (reduce storage) |
| Transcode.Height | 720 | |
| Transcode.GOP | 120 | Long GOP for compression efficiency |
| Transcode.HardwareAccel | auto | Use hardware if available |
| Decode.LowLatency | false | |
| Reconnect.MaxRetries | 10 | Persistent storage |

**Selection criteria:** `StorageMode == "archive"`, storage budget limited, H.265 decode support available on playback side.

### Push Category

#### `push.rtmp.low_latency`

**Use case:** Real-time RTMP push to CDN/live platform with minimal delay.

| Parameter | Value | Rationale |
|---|---|---|
| Transcode.VideoCodec | h264 | RTMP requires H.264 |
| Transcode.AudioCodec | aac | RTMP requires AAC |
| Transcode.Bitrate | 4000 | High quality for live |
| Transcode.Width | 1920 | Full HD |
| Transcode.Height | 1080 | |
| Transcode.GOP | 30 | Short GOP for low latency |
| Transcode.HardwareAccel | auto | |
| Decode.LowLatency | true | Minimal decode buffer |
| Decode.ThreadCount | 4 | |
| Reconnect.MaxBackoff | 5s | Fast reconnection |
| Reconnect.RecoverAfter | 1 | Immediate recovery |
| Health.NoFramesTimeout | 5s | Quick failure detection |

**Selection criteria:** `StorageMode == "live"`, `LatencyMode == "low"`, RTMP output required.

#### `push.srt.robust`

**Use case:** SRT push over unreliable networks with maximum resilience.

| Parameter | Value | Rationale |
|---|---|---|
| Transcode.VideoCodec | h264 | |
| Transcode.AudioCodec | aac | |
| Transcode.Bitrate | 3000 | |
| Transcode.GOP | 60 | |
| Reconnect.MaxRetries | 20 | Very aggressive retry |
| Reconnect.MaxBackoff | 60s | Long backoff for severe outages |
| Reconnect.RecoverAfter | 3 | Require 3 good frames before healthy |
| Health.NoFramesTimeout | 30s | Tolerate long outages |

**Selection criteria:** SRT output, unreliable network conditions, `LatencyMode == "normal"`.

#### `push.cloud.h265_uplink_economy`

**Use case:** Push to cloud with limited uplink bandwidth using H.265.

| Parameter | Value | Rationale |
|---|---|---|
| Transcode.VideoCodec | h265 | Higher compression for limited uplink |
| Transcode.Bitrate | 1200 | Strict bandwidth budget (≤1200 kbps) |
| Transcode.Width | 1280 | 720p for bandwidth savings |
| Transcode.Height | 720 | |
| Transcode.GOP | 90 | |
| Transcode.HardwareAccel | auto | H.265 benefits greatly from HW accel |

**Selection criteria:** `StorageMode == "live"`, limited uplink bandwidth, H.265-compatible endpoint.

#### `push.cloud.h265_uplink_balanced`

**Use case:** Push to cloud with moderate uplink, balancing quality and bandwidth.

| Parameter | Value | Rationale |
|---|---|---|
| Transcode.VideoCodec | h265 | |
| Transcode.Bitrate | 1800 | Moderate budget (≤1800 kbps) |
| Transcode.Width | 1920 | Full HD |
| Transcode.Height | 1080 | |
| Transcode.GOP | 60 | |
| Transcode.HardwareAccel | auto | |

**Selection criteria:** `StorageMode == "live"`, moderate bandwidth, quality priority.

#### `push.cloud.h265_dualstream_main_sub`

**Use case:** Dual-stream push — main (high quality) + sub (low bandwidth).

| Parameter | Value | Rationale |
|---|---|---|
| Transcode.VideoCodec | h265 | |
| Transcode.Bitrate (main) | 2000 | Main stream |
| Transcode.Bitrate (sub) | 600 | Sub stream |
| Transcode.Width (main) | 1920 | Main: full HD |
| Transcode.Height (main) | 1080 | |
| Transcode.Width (sub) | 640 | Sub: low res for preview |
| Transcode.Height (sub) | 360 | |
| Fusion.FanOut | main + sub outputs | |

**Selection criteria:** Dual-stream deployment, main for recording, sub for preview/mobile.

### Transcode Category

#### `transcode.standard.h264_aac`

**Use case:** Maximum compatibility transcoding. Works everywhere.

| Parameter | Value | Rationale |
|---|---|---|
| Transcode.VideoCodec | h264 | Universal codec |
| Transcode.AudioCodec | aac | Universal audio |
| Transcode.Bitrate | 4000 | Good quality default |
| Transcode.Width | 1920 | Full HD |
| Transcode.Height | 1080 | |
| Transcode.GOP | 60 | Standard GOP |
| Transcode.HardwareAccel | auto | |
| Decode.LowLatency | false | |

**Selection criteria:** Default/fallback transcode preset, maximum compatibility required.

### Inspection Category

#### `inspection.ai_realtime`

**Use case:** Real-time AI inspection with audio dropped for performance.

| Parameter | Value | Rationale |
|---|---|---|
| Transcode.VideoCodec | h264 | AI models typically expect H.264 |
| Transcode.AudioCodec | none | Drop audio — AI doesn't need it |
| Transcode.Bitrate | 3000 | Sufficient for AI detection quality |
| Transcode.Width | 1920 | Full resolution for AI accuracy |
| Transcode.Height | 1080 | |
| Transcode.GOP | 30 | Frequent keyframes for random access |
| Decode.LowLatency | true | Real-time AI needs low latency |
| Health.NoFramesTimeout | 2s | Quick failure — AI needs continuous feed |
| Composite.Enabled | false | No compositing for AI |

**Selection criteria:** AI/ML inspection pipeline, `LatencyMode == "low"`, audio not required.

## Preset Selection Logic

The `ProfileSelector` selects presets based on:

1. **ProbeResult** — source codec, resolution, FPS, bitrate, whether live
2. **ProfileConstraint** — storage mode, latency mode
3. **Scoring** — each preset is scored against the constraint; highest score wins

### Fallback Chain

If the selected preset's requirements can't be met (e.g., hardware acceleration unavailable for H.265), the selector falls back through:
```
Selected preset → lower-quality variant → generic transcode → error
```

### Custom Presets

Register custom presets with the selector:

```go
selector := stream.NewProfileSelector(metrics, events)
selector.RegisterProfile(customProfileDef)
```

### Changing Default Preset

```go
api.SetDefaultPreset(stream.PresetTranscodeStandardH264AAC)
```

## Preset vs Explicit Overrides

Presets provide the baseline. Use `OneCallRequest.Overrides` to modify specific fields:

```go
result := api.StartSession(stream.OneCallRequest{
    Preset: stream.PresetPushRtmpLowLatency,
    Overrides: map[string]any{
        "pipeline.transcode.bitrate": 2000,      // override bitrate
        "pipeline.transcode.width":   1280,       // override resolution
    },
})
```

Overrides use dot-path notation to set nested fields in the `SessionSpec`.
