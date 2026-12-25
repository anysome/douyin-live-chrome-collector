# Formats Reference

## Format Registration

VDK uses a handler-based format registry. Formats must be registered before use.

### Registration Functions

```go
import "cnb.cool/svn/vdk/format"

// Register stable formats (zero CGO required)
format.RegisterAll()
// Registers: mp4, ts, rtmp, rtsp, flv, aac, srt, hls

// Register extended formats (some may have limitations)
format.RegisterAllExtended()
// Adds: mkv (demux-only), mp4m (fragmented MP4), rtspv2
```

### Isolated Handler Registry (Recommended for Libraries)

When writing libraries (not applications), avoid polluting the global registry:

```go
handlers := format.StableHandlers()

// Check support before opening
handlers.SupportsInputScheme("rtsp")   // true
handlers.SupportsInputScheme("srt")    // true
handlers.SupportsOutputScheme("rtmp")  // true
handlers.SupportsOutputScheme("hls")   // true
handlers.SupportsInputScheme("webrtc") // false

// Open with isolated handlers
demuxer, err := handlers.Open("rtsp://camera/live")
muxer, err := handlers.Create("output.mp4")
```

## Supported Protocols & URL Schemes

### Input (Demuxer) Protocols

| Protocol | Scheme | Stable? | Notes |
|----------|--------|---------|-------|
| RTSP | `rtsp://` | Yes | TCP/UDP transport, RTSP 1.0 |
| RTMP | `rtmp://` | Yes | Client pull from RTMP server |
| SRT | `srt://` | Yes | Secure Reliable Transport |
| RIST | `rist://` | Yes | Reliable Internet Stream Transport |
| HLS | `http://*.m3u8` | Yes | HTTP Live Streaming (input) |
| WHIP | `https://*/whip` | Yes | WebRTC-HTTP Ingestion Protocol |
| File | `file://`, `/path` | Yes | Local file input |
| GB/T 28181 | `gb28181://` | Yes | Chinese standard surveillance |
| DVR-IP | `dvr://` | Yes | DVR camera protocol |

### Output (Muxer) Formats

| Format | Extension/Scheme | Stable? | Notes |
|--------|-----------------|---------|-------|
| MP4 | `*.mp4` | Yes | Full mux + demux |
| fMP4 | `*.mp4` (fragmented) | Extended (`mp4m`) | For HLS/DASH |
| FLV | `*.flv` | Yes | Flash Video |
| MPEG-TS | `*.ts` | Yes | Transport Stream |
| HLS | `hls:///path/*.m3u8` | Yes | HTTP Live Streaming (output) |
| RTMP | `rtmp://` | Yes | Push to RTMP server |
| SRT | `srt://` | Yes | SRT output |
| MKV | `*.mkv` | Extended (demux-only) | Read-only |
| WebRTC WHEP | `https://*/whep` | Yes | WebRTC playback |

## StableHandlers vs RegisterAll

### `format.RegisterAll()` — Global Registration

```go
// Call once at init/main
format.RegisterAll()

// Now use avutil helpers with auto-discovery
demuxer, _ := avutil.Open("rtsp://camera/live")
muxer, _ := avutil.Create("output.mp4")
```

**Pros**: Simple, one-line setup.
**Cons**: Global state — affects all code in the process. Not safe for libraries.

### `format.StableHandlers()` — Isolated Registry

```go
handlers := format.StableHandlers()
demuxer, _ := handlers.Open("rtsp://camera/live")
muxer, _ := handlers.Create("output.mp4")
```

**Pros**: No global state, safe for libraries, testable.
**Cons**: Slightly more verbose.

**Recommendation**: Use `RegisterAll()` in `main()` for applications. Use `StableHandlers()` in libraries or when testing.

## avutil Helper Functions

```go
import "cnb.cool/svn/vdk/av/avutil"

// Open any supported URL — auto-detects format
demuxer, _ := avutil.Open("rtsp://camera/live")
defer demuxer.Close()

// Create any supported output — auto-detects from extension/scheme
muxer, _ := avutil.Create("output.mp4")
defer muxer.Close()

// Full copy: header + all packets + trailer
avutil.CopyFile(muxer, demuxer)

// Packets only (no header/trailer — for appending)
avutil.CopyPackets(muxer, demuxer)
```

## Format-Specific Configuration

### RTSP

```go
import "cnb.cool/svn/vdk/format/rtsp"

// Client connection
conn, _ := rtsp.Dial("rtsp://admin:pass@192.168.1.100:554/stream")
defer conn.Close()

// Via Stream Builder (recommended)
s, _ := vdk.New().
    Input("rtsp://camera/live").
    WithTimeout(10*time.Second).
    LowLatency().         // UDP transport, reduced buffering
    RTSPTransport("tcp"). // or "udp" — overrides LowLatency
    Done().
    Build()
```

### RTMP

```go
import "cnb.cool/svn/vdk/format/rtmp"

// Client
conn, _ := rtmp.Dial("rtmp://server/app/stream")
defer conn.Close()

// Server
server := &rtmp.Server{
    Addr:          ":1935",
    HandlePublish: func(c *rtmp.Conn) { /* publisher connected */ },
    HandlePlay:    func(c *rtmp.Conn) { /* player connected */ },
}
server.ListenAndServe()
```

### SRT

```go
import "cnb.cool/svn/vdk/format/srt"

conn, _ := srt.DialConfig(ctx, "server:9000", srt.Config{
    Mode:    srt.ModeCaller,
    Latency: 120 * time.Millisecond,
    // StreamID: "live/stream",
})
```

### HLS

```go
import "cnb.cool/svn/vdk/format/hls"

muxer := hls.NewMuxerWithConfig("/var/www/hls/stream.m3u8", hls.MuxerConfig{
    SegmentDuration: 6 * time.Second,
    SegmentCount:    5,
    // Cleanup: true, // delete old segments
})

// Via Stream Builder
s, _ := vdk.New().
    Input("rtsp://camera/live").Done().
    Output("hls:///var/www/hls/stream.m3u8").
    HLSConfig(6*time.Second, 5, true). // duration, playlist size, cleanup
    Done().
    Build()
```

### FLV

```go
import "cnb.cool/svn/vdk/format/flv"

muxer := flv.NewMuxer(writer)
demuxer := flv.NewDemuxer(reader)
```

### MPEG-TS

```go
import "cnb.cool/svn/vdk/format/ts"

muxer := ts.NewMuxer(writer)
demuxer := ts.NewDemuxer(reader)
```

### MP4

```go
import "cnb.cool/svn/vdk/format/mp4"

muxer := mp4.NewMuxer(writer)
demuxer := mp4.NewDemuxer(reader)
```

## Registering Custom Formats

```go
// Create a new format under format/<name>/
// Implement Muxer and/or Demuxer interfaces

import "cnb.cool/svn/vdk/av/avutil"

// Register via Handler
avutil.Handler{
    Name:        "myformat",
    InputScheme: "myproto",
    OutputExt:   []string{".myf"},
    MuxerFactory:  func(w io.Writer) (av.MuxCloser, error) { return NewMuxer(w) },
    DemuxerFactory: func(r io.Reader) (av.DemuxCloser, error) { return NewDemuxer(r) },
}
```
