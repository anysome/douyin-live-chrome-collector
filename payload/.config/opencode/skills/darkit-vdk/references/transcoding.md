# Transcoding Guide

## Overview

VDK provides system-ffmpeg transcoding that requires **no CGO**. It shells out to the system's ffmpeg binary with carefully constructed command-line arguments. This means:

- Zero CGO dependency
- Full hardware acceleration support (NVENC, QSV, AMF, VAAPI, VideoToolbox, etc.)
- Access to all ffmpeg filters and codecs
- Slightly higher latency than CGO frame-level access

## Quick Start

```go
// Simplest possible transcoding
err := vdk.Transcode(ctx, "input.mp4", "output.flv")

// With configuration
err := vdk.QuickTranscode{
    Input:  "input.mp4",
    Output: "output.flv",
    Video:  vdk.VideoConfig{Codec: vdk.VideoH264, Bitrate: 2_500_000},
    Audio:  vdk.AudioConfig{Codec: vdk.AudioAAC, Bitrate: 128_000},
}.Run(ctx)
```

## Video Codecs

| Codec | Constant | Speed | Quality | Compatibility |
|-------|----------|-------|---------|---------------|
| H.264/AVC | `VideoH264` | Fast | Good | Universal |
| H.265/HEVC | `VideoH265` | Medium | Better | Modern browsers, smart TVs |
| H.266/VVC | `VideoH266` | Slow | Best | Limited support |
| VP9 | `VideoVP9` | Medium | Good | WebM/WebRTC |
| AV1 | `VideoAV1` | Slow | Very good | Latest browsers |

**Recommendation**: Use H.264 for maximum compatibility. Use H.265 when targeting modern devices and bandwidth is limited.

## Audio Codecs

| Codec | Constant | Quality | Use Case |
|-------|----------|---------|----------|
| AAC | `AudioAAC` | Good | Universal (streaming, containers) |
| Opus | `AudioOpus` | Excellent | WebRTC, low-latency |
| MP3 | `AudioMP3` | OK | Legacy compatibility |
| FLAC | `AudioFLAC` | Lossless | Archival |
| AC-3 | `AudioAC3` | Good | Surround sound (5.1) |

## Rate Control: CRF vs Bitrate

### Bitrate Mode (CBR/VBR)

```go
Video(vdk.VideoH264).
    Bitrate(2_500_000).  // target bitrate in bits/sec
    RateControl("cbr").  // constant bitrate (default)
    Done()
```

**Use when**: Streaming with constrained bandwidth (RTMP to CDN, SRT, etc.). Ensures predictable bitrates.

### CRF Mode (Constant Quality)

```go
Video(vdk.VideoH264).
    CRF(23).            // 0=lossless, 18=visually lossless, 23=default, 28=low quality
    RateControl("crf").  // or omit — CRF mode when Bitrate=0
    Done()
```

**Use when**: File-based transcoding where quality matters more than file size.

**CRF values**:
| Value | Quality | Size |
|-------|---------|------|
| 0 | Lossless | Huge |
| 18 | Visually lossless | Large |
| 23 | Default (good) | Medium |
| 28 | Low | Small |
| 35+ | Very low | Tiny |

**Rule of thumb**: Each +6 CRF halves the file size.

## Hardware Acceleration

### Platform Guide

| Platform | GPU | Constant | Notes |
|----------|-----|----------|-------|
| NVIDIA | Any (GeForce, Tesla, Quadro) | `HWNVENC` | Best performance, wide support |
| Intel | CPU with iGPU | `HWQSV` | Good on recent CPUs |
| AMD | Radeon/Pro | `HWAMF` | Windows + Linux |
| Linux (generic) | Intel/AMD iGPU | `HWVAAPI` | VA-API driver needed |
| macOS | Apple Silicon / Intel | `HWVideoToolbox` | Built-in hardware encoder |
| ARM Linux | Raspberry Pi 4/5 | `HWV4L2M2M` | V4L2 mem2mem encoder |
| Rockchip | RK3399/RK3588 | `HWRKMPP` | Rockchip MPP |

### Auto-Detection

```go
Video(vdk.VideoH264).
    Hardware(vdk.HWAuto).  // auto-detect best available
    Done()
```

`HWAuto` probes the system for available hardware encoders in order:
NVENC → QSV → AMF → VAAPI → VideoToolbox → V4L2M2M → RKMPP → falls back to software

### NVIDIA NVENC Example

```go
Video(vdk.VideoH264).
    Hardware(vdk.HWNVENC).
    Preset(vdk.PresetMedium).
    Bitrate(4_000_000).
    Done()
```

**NVENC presets** (speed): `p1` (fastest) → `p4` (default) → `p7` (slowest/best quality)

### Intel QSV Example

```go
Video(vdk.VideoH264).
    Hardware(vdk.HWQSV).
    Resolution(1920, 1080).
    Bitrate(3_000_000).
    Done()
```

## Presets

### Built-in Resolution Presets

```go
// Convenience presets set resolution + bitrate for common scenarios
Video(vdk.VideoH264).WithPreset(vdk.Preset720p())     // 1280x720, 2.5 Mbps
Video(vdk.VideoH264).WithPreset(vdk.Preset1080p())    // 1920x1080, 5 Mbps
Video(vdk.VideoH264).WithPreset(vdk.Preset4K())       // 3840x2160, 15 Mbps
Video(vdk.VideoH264).WithPreset(vdk.PresetLowLatency()) // Low-latency settings
```

### Compression Presets

| Preset | Constant | Speed | Quality |
|--------|----------|-------|---------|
| Ultrafast | `PresetUltrafast` | Fastest | Worst |
| Superfast | `PresetSuperfast` | Very fast | Poor |
| Veryfast | `PresetVeryfast` | Fast | Below avg |
| Faster | `PresetFaster` | Fast-ish | Below avg |
| Fast | `PresetFast` | Moderate | Average |
| Medium | `PresetMedium` | Balanced | Good |
| Slow | `PresetSlow` | Slow | Very good |
| Slower | `PresetSlower` | Very slow | Excellent |
| Veryslow | `PresetVeryslow` | Slowest | Best |

**Recommendation**: `PresetMedium` for most cases. `PresetFast` for live streaming. `PresetSlow` for offline encoding.

## Video Filters

```go
// Apply filters in the Transcode() builder
Filter("yadif").           // Deinterlace
Filter("scale=1280:720").  // Scale
Filter("fps=30").          // Frame rate conversion
Filter("drawtext=text='Live':x=10:y=10"). // Text overlay

// Multiple filters (chained)
Filter("yadif,scale=1280:720,fps=30")
```

Common filters:
| Filter | Purpose |
|--------|---------|
| `yadif` | Deinterlace |
| `scale=W:H` | Resize |
| `fps=N` | Frame rate conversion |
| `drawtext=...` | Text overlay |
| `overlay` | Picture-in-picture |
| `crop=W:H:X:Y` | Crop |
| `transpose=N` | Rotate (0-7) |
| `hue=s=0` | Grayscale |
| `eq=brightness=0.1` | Adjust brightness |

## FFmpeg Path Configuration

```go
// Method 1: Environment variable
// Set VDK_FFMPEG_PATH=/usr/local/bin/ffmpeg

// Method 2: In builder
s, _ := vdk.New().
    Input("input.mp4").Done().
    Transcode().
    FFmpegPath("/usr/local/bin/ffmpeg").
    Done().
    Output("output.flv").Done().
    Build()

// Method 3: In QuickTranscode
vdk.QuickTranscode{
    Input:      "input.mp4",
    Output:     "output.flv",
    FFmpegPath: "/usr/bin/ffmpeg",
}.Run(ctx)
```

## Best Practices

1. **Always set `VDK_FFMPEG_PATH`** in production to avoid PATH lookup issues.
2. **Use hardware acceleration** when available — 5-10x faster than software.
3. **Use CBR for streaming**, CRF for file-based transcoding.
4. **Set BFrames to 0** for low-latency streaming (default in VDK).
5. **Monitor transcoding health** via event bus — watch for `EventError`.
6. **Test with `ffmpeg -encoders`** to verify hardware encoder availability on the target system.
7. **Use `QuickTranscode`** for simple cases; use `Builder` for complex pipelines.
