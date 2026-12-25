# Hardware Acceleration Guide

## Overview

The stream framework supports multi-vendor hardware acceleration for video encoding/decoding. Hardware acceleration is transparent to the application — the framework auto-detects available hardware and falls back to software encoding when hardware is unavailable.

## Supported Vendors

| Vendor | Accelerators | Encoder Elements | Decoder Elements |
|--------|-------------|------------------|------------------|
| NVIDIA | nvenc | nvh264enc, nvh265enc | nvh264dec, nvh265dec |
| Intel | qsv, vaapi | qsvh264enc, vaapih264enc | qsvh264dec, vaapih264dec |
| AMD | amf, vaapi | amfh264enc, vaapih264enc | vaapih264dec |
| Rockchip | mpp, v4l2 | mpph264enc, v4l2h264enc | mpph264dec, v4l2h264dec |
| Generic | vaapi, v4l2 | vaapih264enc, v4l2h264enc | vaapih264dec, v4l2h264dec |

## Hardware Hint API

```go
diag := api.DiagnoseHardware(ctx, stream.HardwareHint{
    Strategy: stream.HardwareStrategyAuto,  // or Prefer, Require, Disable
    Vendor:   "nvidia",                     // empty = auto-detect
}, stream.ProfileConstraint{})

// Diagnostic result
fmt.Printf("build=%s confidence=%s\n", diag.Snapshot.BuildMode, diag.Snapshot.Confidence)
// diag.Snapshot.AvailableAccels — list of detected accelerators
// diag.Snapshot.PreferredAccel — selected accelerator
```

## Hardware Strategies

| Strategy | Behavior |
|---|---|
| `HardwareStrategyAuto` | Detect hardware, use if available, fall back to software |
| `HardwareStrategyPrefer` | Prefer hardware, but allow software fallback |
| `HardwareStrategyRequire` | Require hardware; fail if unavailable |
| `HardwareStrategyDisable` | Force software encoding/decoding |

## Vendor-Specific Details

### NVIDIA (nvenc)

**Requirements:**
- NVIDIA GPU with NVENC support (most GTX 10-series and newer)
- NVIDIA driver 470+ (Linux)
- CUDA toolkit not required (nvenc is accessible via VDPAU/NVDEC)
- GStreamer plugin: `gst-plugins-bad` (nvcodec)

**Environment variables:**
```bash
export GST_DEBUG=nvh264enc:3  # Enable nvenc debug logging
```

**Recommended for:**
- H.264/H.265 encoding at 1080p/4K
- AI inference pipelines (NVIDIA GPU shared for encode + inference)
- High-throughput multi-stream scenarios

**Tuning:**
```go
spec.Pipeline.Transcode.HardwareAccel = "nvenc"
spec.Pipeline.Transcode.Bitrate = 4000  // nvenc handles 4K@60fps easily
```

**Known limitations:**
- Concurrent stream count limited by GPU NVENC sessions (consumer GPUs: ~5 simultaneous, datacenter GPUs: more)
- NVENC session limits are GPU-specific (check `nvidia-smi`)

### Intel (qsv / vaapi)

**Requirements:**
- Intel CPU with integrated GPU (6th gen Core "Skylake" or newer)
- Intel Media Driver (`intel-media-driver`) or i965 driver
- GStreamer plugin: `gst-plugins-bad` (vaapi)

**Environment variables:**
```bash
export LIBVA_DRIVER_NAME=iHD      # Use new media driver
export GST_DEBUG=vaapih264enc:3
```

**Recommended for:**
- Edge devices with Intel CPUs (no discrete GPU)
- Cost-sensitive deployments
- H.264 encoding at 1080p

**Known limitations:**
- H.265 encoding quality lower than NVIDIA/AMD
- Limited concurrent sessions on low-end CPUs
- QSV requires specific kernel modules (`i915`)

### AMD (amf / vaapi)

**Requirements:**
- AMD GPU with AMF support (RX 400 series and newer)
- AMDGPU driver (open-source) or PRO driver
- GStreamer plugin: `gst-plugins-bad` (vaapi)

**Environment variables:**
```bash
export GST_DEBUG=vaapih264enc:3
```

**Recommended for:**
- Systems with AMD GPUs
- Cost-effective hardware encoding

**Known limitations:**
- AMF support on Linux is less mature than nvenc
- VAAPI fallback may have lower quality

### Rockchip (mpp / v4l2)

**Requirements:**
- Rockchip SoC with VPU (RK3588, RK3568, RK3399, etc.)
- Rockchip MPP user-space library
- GStreamer plugin: `rockchipmpp` or `v4l2`

**Recommended for:**
- ARM edge devices (RK3588 for AI + encode)
- IoT cameras and embedded systems
- Low-power always-on devices

**Known limitations:**
- Limited to specific Rockchip SoCs
- Driver quality varies by kernel version
- H.265 decode typically faster than encode on older SoCs

## Diagnostic Workflow

### Step 1: Check GStreamer Installation

```bash
# Check GStreamer version
gst-inspect-1.0 --version

# List available encoder elements
gst-inspect-1.0 | grep -E "h264enc|h265enc|nvh264enc|qsvh264enc|vaapih264enc|amfh264enc|mpph264enc|v4l2h264enc"

# Check specific element
gst-inspect-1.0 nvh264enc
```

### Step 2: Run Hardware Diagnostics

```go
diag := api.DiagnoseHardware(ctx, stream.HardwareHint{
    Strategy: stream.HardwareStrategyAuto,
}, stream.ProfileConstraint{})
```

### Step 3: Interpret Results

| BuildMode | Meaning |
|---|---|
| `gogst` | Full GStreamer with hardware acceleration available |
| `nogst` | No GStreamer — pure Go control plane only (no media processing) |
| `software` | GStreamer available but no hardware acceleration detected |

| Confidence | Meaning |
|---|---|
| `high` | Hardware confirmed via direct probe |
| `medium` | Hardware detected via system info, not verified |
| `low` | No hardware detected, software fallback likely |

### Step 4: Handle Failures

```go
diag := api.DiagnoseHardware(ctx, stream.HardwareHint{
    Strategy: stream.HardwareStrategyRequire,
    Vendor:   "nvidia",
}, constraint)

if diag.Snapshot.Confidence == "low" {
    // Hardware not available — fall back to software or abort
    log.Println("WARNING: NVIDIA hardware not detected, falling back to software")
    // Retry with HardwareStrategyAuto
    diag = api.DiagnoseHardware(ctx, stream.HardwareHint{
        Strategy: stream.HardwareStrategyAuto,
    }, constraint)
}
```

## nogst Build Mode

When building without `-tags gogst`:

- `NewGoGSTEngine()` returns a stub engine (no media processing)
- `DiagnoseHardware()` returns advisory-only snapshots (no actual hardware detection)
- `ValidateVideoUnitRequest()` still works
- `StartVideoUnit()` fails with engine error
- Manager still works for source-only or engine-only runtimes

This is useful for:
- Development/testing without GStreamer dependencies
- Control plane services that don't process media
- Environments where CGO is not available (static builds, minimal containers)

## Performance Tuning

### Concurrent Stream Limits

| Platform | Typical Limit | Notes |
|---|---|---|
| NVIDIA RTX 3080 | ~8 streams (1080p30) | Check nvenc session limit |
| Intel i7-12700 | ~4 streams (1080p30) | Shared with display |
| AMD RX 6800 | ~5 streams (1080p30) | |
| RK3588 | ~4 streams (1080p30) | MPP handles 4K@60 easily |
| Software (CPU) | Depends on cores | Typically 2-4 at 1080p30 |

### Memory Requirements

| Resolution | Per-stream memory (HW) | Per-stream memory (SW) |
|---|---|---|
| 720p30 | ~50MB | ~150MB |
| 1080p30 | ~100MB | ~300MB |
| 4K30 | ~200MB | ~800MB |
