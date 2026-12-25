---
name: darkit-vdk
description: "VDK (Video Development Kit) is a modular Go streaming media toolkit providing protocol ingestion (RTSP, RTMP, SRT, RIST, HLS, WebRTC WHIP/WHEP, DVR-IP), container muxing/demuxing (MP4, fMP4, FLV, MPEG-TS, MKV, HLS), codec parsing (H.264, H.265, AV1, VP9, VVC, AAC, Opus, FLAC, MP3, AC-3, G.726), system-ffmpeg transcoding with hardware acceleration (NVENC, QSV, AMF, VAAPI, VideoToolbox), event bus, pub/sub fan-out, stream lifecycle management, ABR HLS laddering, recording, clustering, and OpenTelemetry tracing — all with zero CGO required for stable use."
license: MIT
user-invocable: true
disable-model-invocation: false
---

# VDK — Video Development Kit

## What is VDK?

VDK (`cnb.cool/svn/vdk`) is a comprehensive Go streaming media development kit evolved from joy4. It covers protocol ingestion, codec parsing, container muxing/demuxing, transcoding, relay, recording, and observability. The stable API works without CGO; CGO packages (`cgo/codec`, `cgo/sdk`, `cgo/pipeline`) provide frame-level FFmpeg bindings for advanced use.

**Go version:** 1.25+ | **License:** MIT

## Import Path

```go
import "cnb.cool/svn/vdk"
```

Key sub-packages:

```go
import "cnb.cool/svn/vdk/av"              // Core: Packet, Muxer, Demuxer, CodecData
import "cnb.cool/svn/vdk/av/avutil"        // Handler registry, Open/Create helpers
import "cnb.cool/svn/vdk/av/event"         // Event bus (14 event types, sync/async)
import "cnb.cool/svn/vdk/av/pubsub"        // Publisher-subscriber Queue (fan-out)
import "cnb.cool/svn/vdk/av/pktque"        // Packet filters: WaitKeyFrame, FixTime, AVSync
import "cnb.cool/svn/vdk/stream"           // Builder API, Stream lifecycle, system-ffmpeg transcode
import "cnb.cool/svn/vdk/format"           // Format registration (RegisterAll)
import "cnb.cool/svn/vdk/format/rtmp"      // RTMP client/server
import "cnb.cool/svn/vdk/format/rtsp"      // RTSP client
import "cnb.cool/svn/vdk/format/srt"       // SRT connection
import "cnb.cool/svn/vdk/format/hls"       // HLS muxer
import "cnb.cool/svn/vdk/format/flv"       // FLV muxer/demuxer
import "cnb.cool/svn/vdk/format/ts"        // MPEG-TS muxer/demuxer
import "cnb.cool/svn/vdk/format/mp4"       // MP4 muxer/demuxer
import "cnb.cool/svn/vdk/codec/h264parser" // H.264 NALU/SPS/PPS parsing
import "cnb.cool/svn/vdk/codec/h265parser" // H.265/HEVC parsing
import "cnb.cool/svn/vdk/pkg/manager"      // Stream lifecycle manager
import "cnb.cool/svn/vdk/pkg/streammgr"    // Batch session manager
import "cnb.cool/svn/vdk/pkg/metrics"      // Prometheus metrics
import "cnb.cool/svn/vdk/pkg/recording"    // Recording (Local/S3/GCS)
import "cnb.cool/svn/vdk/pkg/cluster"      // Cluster discovery & load balancing
import "cnb.cool/svn/vdk/pkg/subtitle"     // SRT/ASS/WebVTT/CEA-608/708
import "cnb.cool/svn/vdk/pkg/abr"          // ABR HLS multi-bitrate
import "cnb.cool/svn/vdk/pkg/tracing"      // OpenTelemetry tracing
```

## Core API Reference

### Core Types (`av` package)

```go
// Packet — compressed audio/video data unit
type Packet struct {
    IsKeyFrame bool; Idx int8; CompositionTime time.Duration
    Time time.Duration; Duration time.Duration; Data []byte
}

// CodecData — codec initialization info
type CodecData interface { Type() CodecType }
type VideoCodecData interface { CodecData; Width() int; Height() int }
type AudioCodecData interface {
    CodecData; SampleFormat() SampleFormat; SampleRate() int
    ChannelLayout() ChannelLayout; PacketDuration([]byte) (time.Duration, error)
}

// Muxer / Demuxer interfaces
type Muxer interface { WriteHeader([]CodecData) error; WritePacket(Packet) error; WriteTrailer() error }
type Demuxer interface { Streams() ([]CodecData, error); ReadPacket() (Packet, error) }
type MuxCloser interface { Muxer; Close() error }
type DemuxCloser interface { Demuxer; Close() error }

// CodecType constants
av.H264 av.H265 av.VP8 av.VP9 av.AV1 av.H266 av.AVS2 av.MJPEG           // video
av.AAC av.OPUS av.MP3 av.FLAC av.AC3 av.EAC3 av.G726 av.PCM              // audio
av.PCM_MULAW av.PCM_ALAW av.SPEEX av.NELLYMOSER                         // audio
```

### Open / Create / Copy (`av/avutil`)

```go
format.RegisterAll()  // stable: mp4, ts, rtmp, rtsp, flv, aac, srt, hls
format.RegisterAllExtended()  // + mkv (demux-only), mp4m, rtspv2

demuxer, _ := avutil.Open("rtsp://camera/live")
defer demuxer.Close()
muxer, _ := avutil.Create("output.mp4")
defer muxer.Close()
avutil.CopyFile(muxer, demuxer)   // header + packets + trailer
avutil.CopyPackets(muxer, demuxer)

// Isolated handler registry (recommended for libraries)
handlers := format.StableHandlers()
demuxer, _ := handlers.Open("rtsp://camera/live")
handlers.SupportsInputScheme("rtsp")  // true
handlers.SupportsOutputScheme("rtmp") // true
```

### Stream Builder API (`stream` package)

```go
// Quick relay
err := stream.Relay(ctx, "rtsp://camera/live", "rtmp://server/live/stream")
err := stream.RelayMulti(ctx, "rtsp://camera/live", "rtmp://a/live/s", "rtmp://b/live/s")

// Full builder
s, err := stream.New().
    Name("cam-01").
    Input("rtsp://admin:pass@192.168.1.100:554/live").
    WithTimeout(10 * time.Second).LowLatency().
    Output("rtmp://cdn.example.com/live/cam-01").WithTimeout(5*time.Second).Done().
    Output("hls:///var/www/hls/stream.m3u8").HLSConfig(6*time.Second, 5, true).Done().
    Build()

s.OnEvent(func(e stream.EventData) {
    switch e.Event {
    case stream.EventError:       println("error:", e.Error)
    case stream.EventProgress:    fmt.Printf("FPS: %.1f\n", e.Progress.FPS)
    case stream.EventReconnecting: println("reconnecting...")
    }
})

err = s.Run(ctx)          // Start + Wait (blocking)
err = s.Start(ctx)        // async
s.Pause(); s.Resume(); s.Stop(); s.Wait()
state := s.State()        // Idle/Connecting/Running/Paused/Reconnecting/Stopping/Stopped/Failed
m := s.Metrics()          // FramesIn/Out, BytesIn/Out, BitrateIn/Out, FPS
```

### Transcoding (system FFmpeg, no CGO)

```go
err := stream.Transcode(ctx, "input.mp4", "output.flv")

s, _ := stream.New().Input("input.mp4").
    Transcode().
        Video(stream.VideoH264).Resolution(1280, 720).Bitrate(2_500_000).
            Preset(stream.PresetMedium).Hardware(stream.HWNVENC).CRF(23).Done().
        Audio(stream.AudioAAC).Bitrate(128_000).Stereo().Normalize().Done().
        Filter("yadif").FFmpegPath("/usr/bin/ffmpeg").Done().
    Output("rtmp://server/live/stream").Done().Build()

err := stream.QuickTranscode{Input: "i.mp4", Output: "o.flv",
    Video: stream.VideoConfig{Codec: stream.VideoH265, Bitrate: 5_000_000},
}.Run(ctx)

// Presets: stream.Preset720p() / Preset1080p() / Preset4K() / PresetLowLatency()
```

### Event System (`av/event`)

```go
bus := event.NewBus()  // or NewBusWithOptions(WithAsyncQueue(256, DropOldest))
bus.On(event.Connected, func(d event.Data) { fmt.Printf("[%s] %s\n", d.Protocol, d.URL) })
bus.On(event.StreamReady, func(d event.Data) { fmt.Println("codecs:", len(d.Codec)) })
bus.On(event.Error, func(d event.Data) { fmt.Println(d.Error) })
bus.OnAll(func(d event.Data) { /* all events */ })

// Hook wrappers — automatic event emission
hooked := event.WrapDemuxer(demuxer, event.WithProtocol("rtmp"), event.WithURL(url))
hooked.On(event.StreamReady, func(d event.Data) { /* ... */ })
streams, _ := hooked.Streams()  // auto-emits StreamReady

// Events: Connecting, Connected, Handshaking, Handshaked, StreamReady,
//         PacketRead, PacketWrite, CodecChange, Error, Disconnecting,
//         Disconnected, Reconnecting, Reconnected, Stats
```

### Pub/Sub Queue (`av/pubsub`)

```go
q := pubsub.NewQueue(); q.SetMaxGopCount(2); q.WriteHeader(streams)
cursor := q.Latest()           // newest packet
cursor := q.Oldest()          // oldest buffered
cursor := q.DelayedTime(5*time.Second)
cursor := q.DelayedGopCount(2)
pkt, _ := cursor.ReadPacket() // non-consuming cursor read
q.WritePacket(pkt); q.Close() // cursors return io.EOF
```

### Packet Filters (`av/pktque`)

```go
filters := pktque.Filters{
    &pktque.WaitKeyFrame{},
    &pktque.FixTime{StartFromZero: true, MakeIncrement: true},
    &pktque.AVSync{MaxTimeDiff: 500 * time.Millisecond},
    &pktque.CalcDuration{},
    &pktque.Walltime{},  // wall-clock pacing like ffmpeg -re
}
demuxer := &pktque.FilterDemuxer{Demuxer: raw, Filter: filters}
```

### RTMP / SRT / HLS / FLV

```go
// RTMP client
conn, _ := rtmp.Dial("rtmp://server/app/stream"); defer conn.Close()
// RTMP server
rtmp.Server{Addr: ":1935", HandlePublish: func(c *rtmp.Conn) {}, HandlePlay: func(c *rtmp.Conn) {}}.ListenAndServe()

// SRT
conn, _ := srt.DialConfig(ctx, "server:9000", srt.Config{Mode: srt.ModeCaller, Latency: 120*time.Millisecond})

// HLS
muxer := hls.NewMuxerWithConfig("/out/s.m3u8", hls.MuxerConfig{SegmentDuration: 6*time.Second, SegmentCount: 5})

// FLV muxer/demuxer
muxer := flv.NewMuxer(writer); demuxer := flv.NewDemuxer(reader)
```

### H.264 / H.265 Codec Parsers

```go
spsInfo, _ := h264parser.ParseSPS(spsData)
cd, _ := h264parser.NewCodecDataFromSPSAndPPS(sps, pps)
nalus, _ := h264parser.SplitNALUs(data)
cd, _ := h265parser.NewCodecDataFromVPSAndSPSAndPPS(vps, sps, pps)
```

### Codec Factory (`codec`)

```go
codec.NewOpusCodecData(48000, av.CH_STEREO)
codec.NewPCMMulawCodecData(); codec.NewPCMAlawCodecData(); codec.NewPCMCodecData()
codec.NewSpeexCodecData(16000, av.CH_MONO)
codec.NewG726CodecData(32000, 8000, av.CH_MONO)
```

## Subpackages

| Package         | Purpose                                                              | Stable?       |
| --------------- | -------------------------------------------------------------------- | ------------- |
| `pkg/manager`   | Stream lifecycle with health checks, auto-reconnect, resource limits | Yes           |
| `pkg/streammgr` | Batch source→sink session routing (RTSP→RTMP, FLV→WebRTC, etc.)      | Yes           |
| `pkg/metrics`   | Prometheus collector with `Register`/`Unregister`                    | Yes           |
| `pkg/recording` | `LocalStorage` + S3/MinIO/GCS XML API backends                       | Local stable  |
| `pkg/cluster`   | `StaticDiscovery` + Consul/Etcd/K8s backends                         | Static stable |
| `pkg/subtitle`  | SRT/ASS/WebVTT/CEA-608/708 parsing                                   | Yes           |
| `pkg/abr`       | HLS multi-bitrate ladder via system ffmpeg                           | Yes           |
| `pkg/ai`        | AI enhancer interface & pipeline                                     | Experimental  |
| `pkg/tracing`   | OpenTelemetry tracing                                                | Yes           |
| `cgo/codec`     | FFmpeg CGO encode/decode, hardware accel                             | CGO required  |
| `cgo/pipeline`  | Transcode pipeline management                                        | CGO required  |
| `cgo/sdk`       | High-level transcode SDK/engine                                      | CGO required  |

## Configuration Reference

### Key Builder Fields

| Field                    | Type            | Default        |
| ------------------------ | --------------- | -------------- |
| `Input.Timeout`          | `time.Duration` | `10s`          |
| `Input.LowLatency`       | `bool`          | `false`        |
| `Input.RTSPTransport`    | `string`        | `"tcp"`        |
| `Input.MaxReconnects`    | `int`           | `0` (infinite) |
| `Input.SRTLatency`       | `time.Duration` | `200ms`        |
| `Output.HLSSegmentTime`  | `time.Duration` | `6s`           |
| `Output.HLSPlaylistSize` | `int`           | `5`            |

### Video Transcode

| Field         | Type            | Default     |
| ------------- | --------------- | ----------- |
| `Codec`       | `VideoCodec`    | `h264`      |
| `Bitrate`     | `int`           | `2_000_000` |
| `Preset`      | `Preset`        | `medium`    |
| `Hardware`    | `HardwareAccel` | `auto`      |
| `CRF`         | `int`           | `23`        |
| `RateControl` | `string`        | `cbr`       |
| `BFrames`     | `int`           | `0`         |

### Hardware Acceleration

`HWNVENC` (NVIDIA) · `HWQSV` (Intel) · `HWAMF` (AMD) · `HWVAAPI` (Linux) · `HWVideoToolbox` (macOS) · `HWV4L2M2M` (ARM) · `HWRKMPP` (Rockchip) · `HWAuto` · `HWNone`

## Error Handling

```go
var se *stream.StreamError
if errors.As(err, &se) {
    fmt.Printf("Code: %s (cat=%s) Retryable: %v\n", se.Code, se.Code.Category(), se.Retryable())
}
// Helpers: stream.IsNetworkError(err), stream.IsCodecError(err), stream.IsRetryable(err)
// Ranges: 1xxx=network, 2xxx=protocol, 3xxx=codec, 4xxx=format, 5xxx=hardware, 6xxx=resource, 7xxx=config, 8xxx=state
```

## Best Practices

1. Call `format.RegisterAll()` once at startup, or use isolated `format.StableHandlers()`.
2. Always `defer demuxer.Close()` / `muxer.Close()` to prevent leaks.
3. Use `stream.Builder` for all stream construction — never build `StreamConfig` manually.
4. Set `VDK_FFMPEG_PATH` env var when system ffmpeg is not on PATH.
5. Mount HLS/recording dirs on persistent volumes in production.
6. Place HTTP/RTMP behind a reverse proxy for TLS/auth/rate-limiting.
7. Use `event.WrapDemuxer` for protocol-layer observability without modifying implementations.
8. New protocols: create `format/<name>/`, implement `Muxer`/`Demuxer`, register via `avutil.Handler`.
9. New codecs: create `codec/<name>parser/`, implement `CodecData`, add `av.CodecType`.
10. File naming: `{main}_{responsibility}.go` (e.g., `rtmp_conn_handshake.go`).

## Bundled Resources

The following resource files are available. Read them when the task matches the described scenario.

### Code Templates (assets/)

- `assets/relay.go.tmpl` — Use when setting up stream relay/forwarding (RTSP→RTMP, multi-destination, Builder API with events).
- `assets/transcode.go.tmpl` — Use when transcoding streams with system ffmpeg, including hardware acceleration, video/audio codec config, and filters.
- `assets/rtmp-server.go.tmpl` — Use when building an RTMP server with publish/play handlers, pub/sub fan-out, or relay-to-CDN.
- `assets/event-monitor.go.tmpl` — Use when monitoring stream events (lifecycle, codec changes, errors) with the event bus and WrapDemuxer.
- `assets/quick-transcode.go.tmpl` — Use for minimal-boilerplate transcoding with QuickTranscode struct.

### Reference Documentation (references/)

- `references/formats-reference.md` — Read when the user asks about format registration, supported protocols/containers, StableHandlers vs RegisterAll, or format-specific configuration.
- `references/codec-parsers.md` — Read when the user asks about H.264/H.265 parsing, SPS/PPS extraction, NALU splitting, CodecData creation, or codec factory functions.
- `references/transcoding.md` — Read when the user asks about transcoding presets, hardware acceleration comparison, CRF vs bitrate rate control, video filters, or ffmpeg path configuration.
