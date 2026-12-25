# Fingerprint Spoofing — Detailed Guide

## Overview

Rod provides comprehensive browser fingerprint spoofing via `page.MustWithFingerprint()`. This injects JavaScript overrides before any page script runs, making the browser appear as a different device/browser to fingerprinting services.

## All Fingerprint Fields

### NavigatorFingerprint

Controls `navigator.*` properties — the most commonly fingerprinted surface.

| Field | Type | Description | Detection Risk |
|---|---|---|---|
| `UserAgent` | `*string` | `navigator.userAgent` — **critical**: must match all other fields | High |
| `WebDriver` | `*bool` | `navigator.webdriver` — always set to `false` for stealth | Critical |
| `Language` | `*string` | `navigator.language` — primary language | Medium |
| `Languages` | `*string` | `navigator.languages` — comma-separated list | Low |
| `Platform` | `*string` | `navigator.platform` — OS platform string | High |
| `MaxTouchPoints` | `*int` | `navigator.maxTouchPoints` — 0 for desktop | Medium |
| `Vendor` | `*string` | `navigator.vendor` | Low |
| `AppCodeName` | `*string` | `navigator.appCodeName` | Low |
| `AppName` | `*string` | `navigator.appName` | Low |
| `AppVersion` | `*string` | `navigator.appVersion` | Low |
| `Product` | `*string` | `navigator.product` | Low |
| `ProductSub` | `*string` | `navigator.productSub` | Low |

**Best practice**: If you set `UserAgent`, also set `Platform` and `MaxTouchPoints` to match:
- Windows Chrome: `Platform: "Win32"`, `MaxTouchPoints: 0`
- macOS Chrome: `Platform: "MacIntel"`, `MaxTouchPoints: 0`
- Android Chrome: `Platform: "Linux armv8l"`, `MaxTouchPoints: 5`
- iOS Safari: `Platform: "iPhone"`, `MaxTouchPoints: 5`

### ScreenFingerprint

Controls `screen.*` and `window.*` display properties.

| Field | Type | Description |
|---|---|---|
| `Width` | `*int` | `screen.width` |
| `Height` | `*int` | `screen.height` |
| `AvailWidth` | `*int` | `screen.availWidth` (minus OS UI) |
| `AvailHeight` | `*int` | `screen.availHeight` (minus taskbar) |
| `ColorDepth` | `*int` | `screen.colorDepth` (usually 24) |
| `PixelDepth` | `*int` | `screen.pixelDepth` (usually 24) |
| `DevicePixelRatio` | `*float64` | `window.devicePixelRatio` |

**Common profiles**:
- Standard desktop: 1920×1080, avail 1920×1040, depth 24, ratio 1.0
- Retina MacBook: 1440×900, avail 1440×900, depth 24, ratio 2.0
- 4K monitor: 3840×2160, avail 3840×2080, depth 24, ratio 1.0

**Consistency rule**: `AvailWidth ≤ Width`, `AvailHeight ≤ Height` (always).

### WebGLFingerprint

Controls GPU renderer information — highly unique per device.

| Field | Type | Description |
|---|---|---|
| `Vendor` | `*string` | `UNMASKED_VENDOR_WEBGL` |
| `Renderer` | `*string` | `UNMASKED_RENDERER_WEBGL` |

**How to get real values**:
```go
result := page.MustEval(`() => {
    var c = document.createElement('canvas');
    var gl = c.getContext('webgl');
    var ext = gl.getExtension('WEBGL_debug_renderer_info');
    return {
        vendor: gl.getParameter(ext.UNMASKED_VENDOR_WEBGL),
        renderer: gl.getParameter(ext.UNMASKED_RENDERER_WEBGL)
    }
}`)
```

**Common GPU profiles**:
| GPU | Vendor | Renderer |
|---|---|---|
| NVIDIA RTX 3060 | Google Inc. (NVIDIA) | ANGLE (NVIDIA, NVIDIA GeForce RTX 3060 Direct3D11 vs_5_0 ps_5_0, D3D11) |
| NVIDIA RTX 4070 | Google Inc. (NVIDIA) | ANGLE (NVIDIA, NVIDIA GeForce RTX 4070 Direct3D11 vs_5_0 ps_5_0, D3D11) |
| AMD RX 6700 | Google Inc. (AMD) | ANGLE (AMD, AMD Radeon RX 6700 XT Direct3D11 vs_5_0 ps_5_0, D3D11) |
| Intel UHD 630 | Google Inc. (Intel) | ANGLE (Intel, Intel(R) UHD Graphics 630 Direct3D11 vs_5_0 ps_5_0, D3D11) |
| Apple M1 | Google Inc. (Apple) | Apple GPU |
| macOS SwiftShader | Google Inc. (Intel) | ANGLE (Intel, Intel(R) UHD Graphics 630 Direct3D11 vs_5_0 ps_5_0, D3D11) |

### WebRTCFingerprint

Controls WebRTC IP leak behavior.

| Field | Type | Description |
|---|---|---|
| `Mode` | `*string` | `"default"` (leak real IPs), `"disable"` (disable WebRTC), `"disable_public"` (only disable public IP) |
| `PublicIP` | `*string` | Spoofed public IP (ignored when mode=disable) |
| `LocalIP` | `*string` | Spoofed local IP (ignored when mode=disable) |

**Recommendation**: Use `"disable"` to prevent IP leaks. WebRTC fingerprinting is a primary detection vector.

### CanvasFingerprint

Adds deterministic noise to canvas operations.

| Field | Type | Description |
|---|---|---|
| `Seed` | `*int64` | Fixed seed for deterministic noise (same seed = same fingerprint) |
| `Noise` | `*int` | Noise level in pixels (higher = more variation) |

**How it works**: Rod hooks `CanvasRenderingContext2D` methods (fillText, strokeText, bezierCurveTo, etc.) and adds small, consistent noise to coordinates. This makes each seed produce a unique but reproducible canvas fingerprint.

**Tips**:
- Use the same seed across sessions for consistent identity
- Use `Noise: 1-3` for subtle variation that avoids exact-match detection
- Don't set noise too high (>5) or rendering will be visibly broken

### TimingFingerprint

Spoofs `performance.now()` precision.

| Field | Type | Description |
|---|---|---|
| `Precision` | `*float64` | Reduced precision in microseconds (e.g., 100.0 = 0.1ms) |

**Why it matters**: Real browsers reduce `performance.now()` precision to prevent timing attacks. If your fingerprint reports nanosecond precision, it's a clear bot signal.

**Common values**:
- Chrome: 5.0 (5 microseconds)
- Firefox: 100.0 (0.1 milliseconds)
- Safari: 25.0 (25 microseconds)

### IntlFingerprint

Controls timezone and locale information.

| Field | Type | Description |
|---||---|
| `TimeZone` | `*string` | IANA timezone (e.g., "America/New_York") |
| `TimeZoneName` | `*string` | Long timezone name (e.g., "Eastern Daylight Time") |
| `Locale` | `*string` | BCP 47 locale (e.g., "en-US") |
| `NumberingSystem` | `*string` | Numbering system (e.g., "latn") |

## Common Detection Vectors

### 1. `navigator.webdriver`
**Critical** — always the first check. Set `WebDriver: rod.Ptr(false)`.

### 2. Chrome automation flags
Rod handles these automatically by setting the `--disable-blink-features=AutomationControlled` launch flag. Verify with:
```go
isChromeAutomation := page.MustEval(
    `() => navigator.plugins.length === 0 && navigator.languages === undefined`,
).Bool()
```

### 3. CDP detection
Remote debugging leaves detectable traces:
```javascript
// Detection: check for specific global variables
window.cdc_adoQpoasnfa76pfcZLmcfl_Array
window.cdc_adoQpoasnfa76pfcZLmcfl_Promise
window.cdc_adoQpoasnfa76pfcZLmcfl_Symbol
```
Rod automatically removes these variables.

### 4. `navigator.plugins` consistency
Headless Chrome may have an empty plugins array. Rod can spoof this, but it's generally handled by the fingerprint injection.

### 5. `window.chrome` object
Ensure `window.chrome` exists with proper properties (runtime, csi, loadTimes).

### 6. Consistency checks
Anti-bot systems cross-reference all fingerprint fields. Key consistency rules:
- User-Agent OS must match Platform
- User-Agent device type must match MaxTouchPoints
- Screen resolution must match DevicePixelRatio
- Timezone must match Intl settings
- WebGL vendor/renderer must be a real GPU combination
- Language/Languages must be consistent with User-Agent Accept-Language

## Complete Stealth Example

```go
// Production-ready stealth configuration
webdriver := false
page.MustWithFingerprint(&rod.Fingerprint{
    Navigator: &rod.NavigatorFingerprint{
        UserAgent:      rod.Ptr("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"),
        WebDriver:      &webdriver,
        Language:       rod.Ptr("en-US"),
        Languages:      rod.Ptr("en-US,en"),
        Platform:       rod.Ptr("Win32"),
        MaxTouchPoints: rod.Ptr(0),
        Vendor:         rod.Ptr("Google Inc."),
    },
    Screen: &rod.ScreenFingerprint{
        Width:       rod.Ptr(1920),
        Height:      rod.Ptr(1080),
        AvailWidth:  rod.Ptr(1920),
        AvailHeight: rod.Ptr(1040),
        ColorDepth:  rod.Ptr(24),
        PixelDepth:  rod.Ptr(24),
    },
    WebGL: &rod.WebGLFingerprint{
        Vendor:   rod.Ptr("Google Inc. (NVIDIA)"),
        Renderer: rod.Ptr("ANGLE (NVIDIA, NVIDIA GeForce RTX 3060 Direct3D11 vs_5_0 ps_5_0, D3D11)"),
    },
    WebRTC: &rod.WebRTCFingerprint{
        Mode: rod.Ptr("disable"),
    },
    Canvas: &rod.CanvasFingerprint{
        Seed: rod.Ptr(int64(42)),
        Noise: rod.Ptr(1),
    },
    Timing: &rod.TimingFingerprint{
        Precision: rod.Ptr(5.0),
    },
    Intl: &rod.IntlFingerprint{
        TimeZone: rod.Ptr("America/New_York"),
        Locale:   rod.Ptr("en-US"),
    },
}, func() {
    page.MustNavigate("https://target-site.com")
})
```

## Testing Your Fingerprint

Use these sites to verify your fingerprint looks legitimate:
- https://bot.sannysoft.com/
- https://arh.antoinevastel.com/bots/areyouheadless
- https://infosimples.github.io/detect-headless/
- https://abrahamjuliot.github.io/creepjs/
- https://browserleaks.com/
