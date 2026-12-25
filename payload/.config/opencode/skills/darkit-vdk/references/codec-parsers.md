# Codec Parsers Reference

## H.264 Parser (`cnb.cool/svn/vdk/codec/h264parser`)

### NALU (Network Abstraction Layer Unit)

H.264 bitstreams consist of NALUs separated by start codes (`00 00 00 01` or `00 00 01`).

```go
import "cnb.cool/svn/vdk/codec/h264parser"

// Split raw H.264 bitstream into individual NALUs
nalus, err := h264parser.SplitNALUs(bitstreamData)
for _, nalu := range nalus {
    naluType := nalu[0] & 0x1F
    fmt.Printf("NALU type=%d size=%d\n", naluType, len(nalu))
}
```

### NALU Types

| Type | Name | Description |
|------|------|-------------|
| 1 | Non-IDR | Non-keyframe slice |
| 5 | IDR | Keyframe slice |
| 6 | SEI | Supplemental Enhancement Info |
| 7 | SPS | Sequence Parameter Set |
| 8 | PPS | Picture Parameter Set |
| 9 | AUD | Access Unit Delimiter |

### SPS (Sequence Parameter Set) Parsing

```go
// Parse SPS to extract video dimensions and profile info
spsInfo, err := h264parser.ParseSPS(spsNALUData)
if err != nil {
    log.Fatal(err)
}

fmt.Printf("Width: %d, Height: %d\n", spsInfo.Width, spsInfo.Height)
fmt.Printf("Profile: %d, Level: %.1f\n", spsInfo.ProfileIDC, spsInfo.LevelIDC/10.0)
```

### Creating CodecData from SPS/PPS

```go
// Method 1: From raw SPS + PPS NALUs
codecData, err := h264parser.NewCodecDataFromSPSAndPPS(spsBytes, ppsBytes)

// Method 2: From bitstream — extracts SPS/PPS automatically
// Typically called when receiving codec initialization from RTSP/RTP
codecData, err := h264parser.NewCodecDataFromStream(bitstream)

// codecData implements av.VideoCodecData
width := codecData.Width()   // int
height := codecData.Height() // int
codecType := codecData.Type() // av.H264
```

### Common Patterns

```go
// Extract SPS/PPS from Annex-B bitstream
func extractSPSPPS(bitstream []byte) ([]byte, []byte) {
    nalus, _ := h264parser.SplitNALUs(bitstream)
    var sps, pps []byte
    for _, nalu := range nalus {
        naluType := nalu[0] & 0x1F
        switch naluType {
        case 7: // SPS
            sps = nalu
        case 8: // PPS
            pps = nalu
        }
    }
    return sps, pps
}

// Convert Annex-B to AVCC format (for FLV/MP4)
// (Handled internally by format/flv and format/mp4 muxers)
```

## H.265/HEVC Parser (`cnb.cool/svn/vdk/codec/h265parser`)

### NALU Types (HEVC)

| Type | Name | Description |
|------|------|-------------|
| 0-15 | VCL | Video coding layer (slices) |
| 16-21 | VCL | Various slice types |
| 32 | VPS | Video Parameter Set |
| 33 | SPS | Sequence Parameter Set |
| 34 | PPS | Picture Parameter Set |
| 35 | AUD | Access Unit Delimiter |
| 39 | SEI | Supplemental Enhancement Info |

### Creating CodecData from VPS/SPS/PPS

```go
import "cnb.cool/svn/vdk/codec/h265parser"

// H.265 requires VPS in addition to SPS/PPS
codecData, err := h265parser.NewCodecDataFromVPSAndSPSAndPPS(vpsBytes, spsBytes, ppsBytes)

width := codecData.Width()
height := codecData.Height()
codecType := codecData.Type() // av.H265
```

### Common Patterns

```go
// Extract VPS/SPS/PPS from HEVC Annex-B bitstream
func extractHEVCParams(bitstream []byte) ([]byte, []byte, []byte) {
    nalus, _ := h264parser.SplitNALUs(bitstream) // reuse H.264 splitter — start codes are the same
    var vps, sps, pps []byte
    for _, nalu := range nalus {
        // HEVC NALU type is in bits 1-6 of first byte
        naluType := (nalu[0] >> 1) & 0x3F
        switch naluType {
        case 32: // VPS
            vps = nalu
        case 33: // SPS
            sps = nalu
        case 34: // PPS
            pps = nalu
        }
    }
    return vps, sps, pps
}
```

## CodecData Interface

All codec data types implement the `av.CodecData` interface:

```go
// Base interface
type CodecData interface {
    Type() CodecType
}

// Video-specific
type VideoCodecData interface {
    CodecData
    Width() int
    Height() int
}

// Audio-specific
type AudioCodecData interface {
    CodecData
    SampleFormat() SampleFormat
    SampleRate() int
    ChannelLayout() ChannelLayout
    PacketDuration([]byte) (time.Duration, error)
}
```

## Codec Factory Functions

```go
import "cnb.cool/svn/vdk/codec"

// Audio codec creation
codec.NewOpusCodecData(48000, av.CH_STEREO)     // Opus
codec.NewPCMMulawCodecData()                      // G.711 μ-law
codec.NewPCMAlawCodecData()                       // G.711 A-law
codec.NewPCMCodecData()                           // Raw PCM
codec.NewSpeexCodecData(16000, av.CH_MONO)        // Speex
codec.NewG726CodecData(32000, 8000, av.CH_MONO)  // G.726
```

## Supported Codec Types

```go
// Video
av.H264   // H.264/AVC
av.H265   // H.265/HEVC
av.H266   // H.266/VVC
av.VP8    // VP8
av.VP9    // VP9
av.AV1    // AV1
av.MJPEG  // Motion JPEG
av.AVS2   // AVS2 (Chinese standard)

// Audio
av.AAC        // Advanced Audio Coding
av.OPUS       // Opus
av.MP3        // MP3
av.FLAC       // FLAC
av.AC3        // AC-3 (Dolby Digital)
av.EAC3       // Enhanced AC-3
av.G726       // G.726 ADPCM
av.PCM        // Raw PCM
av.PCM_MULAW  // G.711 μ-law
av.PCM_ALAW   // G.711 A-law
av.SPEEX      // Speex
av.NELLYMOSER // Nellymoser Asao
```

## Parsing Codec Data from Containers

When receiving streams from RTSP (SDP) or other protocols, codec initialization data arrives differently:

| Protocol | H.264 Init | H.265 Init |
|----------|-----------|-----------|
| RTSP/RTP | `sprop-parameter-sets` in SDP | `sprop-vps,sprop-sps,sprop-pps` |
| RTMP | `avc1` box in metadata | `hev1`/`hvc1` box |
| MP4 | `avcC` box | `hvcC` box |
| FLV | First video tag with AVC sequence header | First video tag with HEVC sequence header |
| MPEG-TS | PAT/PMT + SPS/PPS in stream | PAT/PMT + VPS/SPS/PPS in stream |

VDK's format packages handle this extraction internally — you typically only need to manually parse when working with raw bitstreams.
