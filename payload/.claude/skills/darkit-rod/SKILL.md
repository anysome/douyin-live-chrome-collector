---
name: darkit-rod
description: "Use this skill whenever the user needs to automate a Chromium browser with Go — web scraping, E2E testing, screenshots, PDF generation, request hijacking, form filling, file download, or any DevTools Protocol (CDP) interaction. Triggers on keywords like browser automation, headless Chrome, Rod, go-rod, CDP, page.Navigate, Element.Click, HijackRequests, fingerprint spoofing, screencast, or DOM snapshot. Covers the full public API: Browser, Page, Element, Keyboard, Mouse, Touch, HijackRouter, and all Must-prefixed helpers."
license: MIT
user-invocable: true
disable-model-invocation: false
---

# Rod — DevTools Protocol Driver for Go

## What is Rod?

Rod is a high-level Go driver directly built on the [Chrome DevTools Protocol](https://chromedevtools.github.io/devtools-protocol). It provides a fluent, chainable API for browser automation — launching browsers, navigating pages, querying/interacting with DOM elements, intercepting network requests, generating screenshots/PDFs, and spoofing browser fingerprints. Rod auto-downloads browser binaries, supports headless and headful modes, handles nested iframes and Shadow DOM, and offers zero zombie processes via leakless process management.

## Import Path

```go
import "github.com/go-rod/rod"
```

Module: `github.com/go-rod/rod` (Go 1.21+)

Sub-packages used internally:

| Sub-package | Import Path | Purpose |
|---|---|---|
| `proto` | `github.com/go-rod/rod/lib/proto` | Auto-generated CDP types and method bindings |
| `launcher` | `github.com/go-rod/rod/lib/launcher` | Browser binary discovery, download, and launch |
| `input` | `github.com/go-rod/rod/lib/input` | Keyboard key definitions and mouse encoding |
| `devices` | `github.com/go-rod/rod/lib/devices` | Device emulation presets (iPhone, Pixel, etc.) |
| `defaults` | `github.com/go-rod/rod/lib/defaults` | CLI flag / env var defaults (`-rod=show,trace`) |
| `cdp` | `github.com/go-rod/rod/lib/cdp` | Low-level WebSocket CDP client |
| `fingerprint` | `github.com/go-rod/rod/lib/fingerprint` | Browser fingerprint override scripts |

## Core API Reference

### Browser — Top-level controller

```go
// Create and connect (auto-launches browser if needed)
browser := rod.New().MustConnect()
defer browser.MustClose()

// Connect to a remote browser via WebSocket URL
browser := rod.New().ControlURL("ws://localhost:9222").MustConnect()

// Incognito context
incognito := browser.MustIncognito()

// Create a new tab
page := browser.MustPage("https://example.com")

// List all open pages
pages := browser.MustPages()

// Cookies
cookies := browser.MustGetCookies()
browser.MustSetCookies(cookie1, cookie2)

// HTTP auth handler
go browser.MustHandleAuth("user", "pass")()

// Download files
wait := browser.MustWaitDownload()
page.MustElement("a").MustClick()
data := wait() // []byte of downloaded file

// Wait for a new page opened by the current one
newPage := page.MustWaitOpen()()

// Browser version info
info := browser.MustVersion()

// Ignore cert errors (useful with MITM proxies)
browser.MustIgnoreCertErrors(true)

// Enable trace logging and slow-motion for debugging
browser := rod.New().Trace(true).SlowMotion(2*time.Second).MustConnect()

// Monitor — serves a web UI showing screenshots of all tabs
launcher.Open(browser.ServeMonitor(":9223"))
```

**Key Browser methods:**

| Method | Signature | Description |
|---|---|---|
| `New` | `() *Browser` | Create controller |
| `Connect` | `(headers ...http.Header) error` | Connect to browser |
| `Close` | `() error` | Close browser or incognito context |
| `Page` | `(opts proto.TargetCreateTarget) (*Page, error)` | Open new tab |
| `Pages` | `() (Pages, error)` | List all tabs |
| `Incognito` | `() (*Browser, error)` | New incognito context |
| `GetCookies` | `() ([]*proto.NetworkCookie, error)` | Get browser cookies |
| `SetCookies` | `(cookies []*proto.NetworkCookieParam) error` | Set cookies (nil clears all) |
| `HandleAuth` | `(username, password string) func() error` | Handle HTTP basic auth |
| `WaitDownload` | `(dir string) func() *proto.PageDownloadWillBegin` | Wait for next download |
| `IgnoreCertErrors` | `(enable bool) error` | Toggle cert error ignore |
| `Version` | `() (*proto.BrowserGetVersionResult, error)` | Browser version info |
| `HijackRequests` | `() *HijackRouter` | Intercept all browser requests |
| `ServeMonitor` | `(host string) string` | Start monitoring web UI |

**Configuration chain methods:** `.ControlURL()`, `.SlowMotion()`, `.Trace()`, `.Monitor()`, `.Logger()`, `.Client()`, `.DefaultDevice()`, `.NoDefaultDevice()`

---

### Page — Webpage control

```go
page := browser.MustPage("https://example.com")

// Navigation and history
page.MustNavigate("https://example.com").MustWaitLoad()
page.MustReload()
page.MustNavigateBack()
page.MustNavigateForward()

// Window management
page.MustSetWindow(0, 0, 1280, 800)
page.MustWindowFullscreen()
page.MustWindowMinimize()

// Device emulation
page.MustEmulate(devices.IPadPro11)  // or devices.Clear to reset
page.MustSetViewport(1920, 1080, 1.0, false)

// User agent and headers
page.MustSetUserAgent()  // uses default Mac Chrome UA
page.MustSetExtraHeaders("X-Custom", "value")

// Cookies and URL blocking
page.MustSetCookies(&proto.NetworkCookieParam{Name: "k", Value: "v"})
page.MustSetBlockedURLs("*/api/logout/*")

// Page info
html := page.MustHTML()
title := page.MustElement("title").MustText()

// JavaScript evaluation
result := page.MustEval(`(a, b) => a + b`, 1, 2)           // gson.JSON
text := page.MustEval(`() => document.title`).String()

// Typed eval decoding into Go structs
var data struct { Title string `json:"title"` }
page.MustEvalInto(&data, `() => ({ title: document.title })`)

// Expose Go function to JS (call via window.add({}).then(...))
stop := page.MustExpose("add", func(gson.JSON) (interface{}, error) {
    return map[string]int{"result": 42}, nil
})

// Inject script before any page script runs
page.MustEvalOnNewDocument(`window.__test = true`)
page.MustAddScriptTag("https://cdn.example.com/lib.js")
page.MustAddStyleTag("", "body { background: red }")

// Screenshots and PDF
page.MustScreenshot("screenshot.png")              // viewport
page.MustScreenshotFullPage("full.png")             // full page
page.MustPDF("output.pdf")
img, _ := page.ScrollScreenshot(&rod.ScrollScreenshotOptions{Format: proto.PageCaptureScreenshotFormatJpeg, Quality: gson.Int(90)})

// Screencast frame stream
frames := page.MustStartScreencast(&rod.ScreencastOptions{BufferSize: 16})
for frame := range frames { /* frame is []byte JPEG */ }
page.MustStopScreencast()

// Wait helpers
page.MustWaitLoad()                          // window.onload
page.MustWaitStable()                        // load + request idle + DOM stable
wait := page.MustWaitRequestIdle("*.api.*")  // no active network requests
page.MustWaitNavigation()                    // lifecycle NetworkAlmostIdle

// Handle dialogs and file choosers
wait, handle := page.MustHandleDialog()
go page.MustElement("button").MustClick()
wait(); handle(true, "prompt text")

setFiles := page.MustHandleFileDialog()
page.MustElement("input[type=file]").MustClick()
setFiles("/path/to/file.pdf")

// Wait for popup page
newPage := page.MustWaitOpen()()
```

**Key Page methods:**

| Method | Description |
|---|---|
| `Navigate`, `Reload`, `NavigateBack`, `NavigateForward` | Navigation |
| `WaitLoad`, `WaitStable`, `WaitDOMStable`, `WaitRequestIdle`, `WaitIdle`, `WaitRepaint` | Wait helpers |
| `Screenshot`, `ScrollScreenshot`, `PDF` | Capture output |
| `StartScreencast`, `StopScreencast` | Frame streaming |
| `Eval`, `EvalInto`, `Evaluate`, `Expose`, `EvalOnNewDocument` | JS execution |
| `HandleDialog`, `HandleFileDialog` | UI dialogs |
| `AddScriptTag`, `AddStyleTag` | Inject resources |
| `Emulate`, `SetViewport`, `SetUserAgent` | Device emulation |
| `GetWindow`, `SetWindow` | Window management |
| `Cookies`, `SetCookies`, `SetExtraHeaders`, `SetBlockedURLs` | Network config |
| `WaitOpen`, `WaitNavigation` | Page lifecycle |
| `CaptureDOMSnapshot` | Full DOM snapshot |
| `GetResource` | Fetch resource content by URL |
| `InsertText` | Paste text into focused element |
| `SetDocumentContent` | Replace page HTML |
| `EachEvent`, `WaitEvent`, `Event` | CDP event subscription |
| `HTML`, `Info` | Page metadata |

---

### Element — DOM interaction

```go
el := page.MustElement("#btn")                      // CSS selector
el := page.MustElementR("span", "Submit.*")       // CSS + regex text match
el := page.MustElementX("//button[@id='btn']")    // XPath
el := page.MustSearch("Submit")                   // searches iframes/shadow DOM
els := page.MustElements("li")                    // all matching
has, _, _ := page.Has(".modal")                  // existence check (no retry)

// Actions (auto-scroll, wait interactable, wait enabled)
el.MustClick()
el.MustDoubleClick().MustHover().MustTap()
el.MustFocus().MustBlur()

// Input
el.MustInput("hello world")
el.MustSelectAllText().MustInput("")              // clear then input
el.MustType(input.KeyA, input.KeyB, input.Enter)
el.MustInputTime(time.Now()).MustInputColor("#ff0000")
el.MustSetFiles("/path/to/file.png")
el.MustSelect("Option 1", "Option 2")

// Element info
text := el.MustText(); html := el.MustHTML()
attr := el.MustAttribute("href")      // *string
prop := el.MustProperty("value")     // gson.JSON
el.MustDescribe()

// Traversal
el.MustParent().MustNext().MustPrevious()
el.MustElements("li")
iframe := el.MustElement("iframe").MustFrame()
shadow := el.MustShadowRoot()

// Wait helpers
el.MustWaitVisible().MustWaitStable().MustWaitInteractable()

// Screenshots, resources, canvas
el.MustScreenshot("el.png").MustCanvasToImage()
el.MustResource().MustBackgroundImage()

// JS evaluation (this = element)
el.MustEval(`() => this.classList.add('active')`)

// Race selectors — wait for first match among multiple selectors
el := page.Race().
    Element(".success-btn").MustHandle(func(e *rod.Element) {
        fmt.Println("Success:", e.MustText())
    }).
    Element(".error-msg").
    MustDo()
```

**Key Element methods:**

| Method | Description |
|---|---|
| `Click`, `DoubleClick`, `Hover`, `Tap`, `Focus`, `Blur` | Interaction |
| `Input`, `Type`, `InputTime`, `InputColor`, `SetFiles` | Text/file input |
| `Select`, `SelectText`, `SelectAllText` | Selection |
| `Text`, `HTML`, `Attribute`, `Property`, `Disabled`, `Visible` | Properties |
| `Parent`, `Next`, `Previous`, `Elements`, `Frame`, `ShadowRoot` | Traversal |
| `WaitVisible`, `WaitStable`, `WaitInteractable`, `WaitEnabled` | Wait helpers |
| `Screenshot`, `CanvasToImage`, `Resource`, `BackgroundImage` | Media |
| `Shape`, `Interactable`, `Matches`, `Equal`, `ContainsElement` | State checks |
| `Eval`, `Evaluate`, `EvalInto` | JS execution |
| `ScrollIntoView`, `MoveMouseOut` | Scroll |
| `GetXPath`, `Describe` | Inspection |
| `Remove`, `Release` | Cleanup |

---

### Input Devices — Keyboard, Mouse, Touch

```go
// Keyboard
page.Keyboard.MustType(input.KeyA, input.KeyB, input.Enter)

// Key combos (Ctrl+C, Cmd+A, etc.)
page.MustKeyActions().
    Press(input.Control).Type(input.A).Release(input.Control).
    MustDo()

// Mouse
page.Mouse.MustMoveTo(100, 200)
page.Mouse.MustClick(proto.InputMouseButtonLeft)
page.Mouse.MustScroll(0, 500)  // scroll down 500px
page.Mouse.MustMoveLinear(proto.NewPoint(300, 300), 10) // smooth move

// Touch
page.Touch.MustTap(100, 200)
page.Touch.MustStart(&proto.InputTouchPoint{X: 100, Y: 200})
page.Touch.MustMove(&proto.InputTouchPoint{ID: 0, X: 150, Y: 250})
page.Touch.MustEnd()
```

---

### HijackRouter — Request/Response Interception

```go
router := browser.HijackRequests()  // or page.HijackRequests()
defer router.MustStop()

router.MustAdd("*.js", func(ctx *rod.Hijack) {
    ctx.Request.Req().Header.Set("X-Custom", "value")
    _ = ctx.LoadResponse(http.DefaultClient, true)    // fetch real response
    ctx.Response.SetBody(ctx.Response.Body() + "\nconsole.log('hijacked')")
})
router.MustAdd("*/api/data", func(ctx *rod.Hijack) {
    ctx.Response.SetHeader("Content-Type", "application/json")
    ctx.Response.SetBody(`{"status": "ok"}`)
})
go router.Run()
```

**Key Hijack types:**

| Type | Key Methods |
|---|---|
| `HijackRouter` | `Add(pattern, resourceType, handler)`, `Remove(pattern)`, `Run()`, `Stop()` |
| `HijackRequest` | `URL()`, `Method()`, `Header()`, `Body()`, `JSONBody()`, `Req()`, `SetBody()`, `IsNavigation()` |
| `HijackResponse` | `SetHeader(k, v)`, `AddHeader(k, v)`, `SetBody(obj)`, `Fail(reason)`, `LoadResponse()` |

---

### Fingerprint Spoofing

```go
webdriver := false
page.MustWithFingerprint(&rod.Fingerprint{
    Navigator: &rod.NavigatorFingerprint{
        UserAgent: rod.Ptr("CustomAgent/1.0"), WebDriver: &webdriver,
    },
    Screen: &rod.ScreenFingerprint{Width: rod.Ptr(1920), Height: rod.Ptr(1080)},
    Intl: &rod.IntlFingerprint{TimeZone: rod.Ptr("America/New_York")},
    WebGL: &rod.WebGLFingerprint{Vendor: rod.Ptr("Google Inc. (NVIDIA)"),
        Renderer: rod.Ptr("ANGLE (NVIDIA GeForce RTX 3060)")},
    WebRTC: &rod.WebRTCFingerprint{Mode: rod.Ptr("disable"), PublicIP: rod.Ptr("1.2.3.4")},
    Canvas: &rod.CanvasFingerprint{Seed: rod.Ptr(int64(42)), Noise: rod.Ptr(2)},
    Timing: &rod.TimingFingerprint{Precision: rod.Ptr(100.0)},
}, func() { page.MustNavigate("https://example.com") })
```

`rod.Ptr(v)` wraps a value as a pointer — nil means "don't override".

---

## Configuration Reference

### Environment Variables / CLI Flags

Use `-rod=key,value` or set `ROD_FLAGS` env var:

| Flag | Description |
|---|---|
| `show` | Disable headless mode |
| `trace` | Enable visual input tracing |
| `slow=1s` | Slow motion delay between actions |
| `monitor` | Enable monitoring web UI |
| `devtools` | Auto-open DevTools for tabs |
| `dir=path` | Browser user data directory |
| `bin=path` | Custom browser binary path |
| `port=9222` | Remote debugging port |
| `proxy=host:port` | Proxy server |
| `url=ws://...` | Remote browser WebSocket URL |

### Launcher Customization

```go
u := launcher.New().
    Headless(false).
    Bin("/usr/bin/chromium").
    Proxy("socks5://127.0.0.1:1080").
    UserDataDir("/path/to/profile").
    Set("disable-gpu").
    Delete("no-sandbox").
    MustLaunch()

browser := rod.New().ControlURL(u).MustConnect()
```

---

## Context, Timeout, and Sleeper

`Context`, `Timeout`, `WithCancel`, `Sleeper` are chainable on `Browser`, `Page`, and `Element`:

```go
page.Timeout(10*time.Second).MustElement(".result").MustText()  // timeout scope
page.CancelTimeout().MustWaitLoad()  // cancel timeout
page.Sleeper(mySleeper).MustElement("input")  // custom retry strategy
_, err := page.Sleeper(rod.NotFoundSleeper).Element("input")  // no retry
```

---

## Error Handling

Rod uses two patterns — `Must*` panics (good for scripts) and standard errors (production):

```go
el := page.MustElement("button").MustClick()  // panic on error
el, err := page.Element("button")             // standard error
err = rod.Try(func() { page.MustElement("button").MustClick() })  // recover panic
````

**Key error types:**

| Error | When |
|---|---|
| `*ElementNotFoundError` | Selector matches nothing |
| `*EvalError` | JS exception during evaluation |
| `*NavigationError` | Page navigation fails |
| `*NotInteractableError` | Element covered or invisible |
| `*CoveredError` | Element hidden behind another |
| `*InvisibleShapeError` | Element has no visible area |
| `*NoShadowRootError` | No shadow root on element |
| `*PageCloseCanceledError` | beforeunload cancelled |

Use `errors.Is()` and `errors.As()` for type checking.

---

## Concurrency Utilities

```go
pool := rod.NewPagePool(3)  // limit concurrent pages
page := pool.MustGet(func() *rod.Page { return browser.MustIncognito().MustPage() })
defer pool.Put(page)
pool.Cleanup(func(p *rod.Page) { p.MustClose() })

sr, _ := page.PDF(&proto.PagePrintToPDF{})  // StreamReader for large responses
data, _ := io.ReadAll(sr); sr.Close()
```

---

## Direct CDP Access

```go
_ = proto.PageSetAdBlockingEnabled{Enabled: true}.Call(page)  // type-safe
_, _ = page.Call(ctx, "", "Page.setAdBlockingEnabled", map[string]bool{"enabled": true})  // raw JSON
```

---

## Best Practices

1. **Always defer `browser.MustClose()`** — prevents zombie processes
2. **Use `MustWaitStable()` before clicking animated elements** — ensures layout is settled
3. **Use `Race()` for branching UI outcomes** — login success vs. error message
4. **Use `Incognito()` for parallel page isolation** — prevents cookie/session interference
5. **Use `HijackRequests` for mocking APIs** in tests instead of real network calls
6. **Set `SlowMotion` and `Trace` for debugging** — visual feedback for automation steps
7. **Use `Search()` for iframes/shadow DOM** — it traverses nested contexts automatically
8. **Prefer `WaitRequestIdle()` over `time.Sleep`** — wait for actual network quiescence
9. **Use `PagePool` for concurrent scraping** — limit resource usage with bounded concurrency
10. **Use `rod.Ptr()` for fingerprint fields** — nil means "don't override", non-nil overrides even zero values

## Bundled Resources

The following resource files are available. Read them when the task matches the described scenario.

### Code Templates (assets/)
- `assets/basic-navigation.go.tmpl` — Use when the user needs to automate basic browser interactions: page navigation, finding elements by CSS/XPath/regex, clicking, form filling, screenshots, and window management. A good starting point for any Rod script.
- `assets/web-scraper.go.tmpl` — Use when the user needs to scrape data from websites. Covers pagination, structured data extraction into Go structs, concurrent scraping via PagePool with incognito isolation, and CSV output.
- `assets/e2e-test.go.tmpl` — Use when writing end-to-end tests with Go's testing package. Covers test setup/teardown, browser lifecycle management, incognito page isolation per test, assertion helpers (text, visibility, URL), automatic screenshots on failure, and the Race() pattern for branching UI outcomes.
- `assets/request-hijack.go.tmpl` — Use when the user needs to intercept, log, modify, or mock HTTP requests/responses. Covers request logging, API mocking with fake JSON, error simulation, response body modification, header injection, request body inspection, resource blocking (images/ads/tracking), and page-scoped hijacking.
- `assets/fingerprint-spoof.go.tmpl` — Use when the user needs to spoof browser fingerprints to avoid bot detection. Covers basic and comprehensive fingerprint configurations including Navigator, Screen, WebGL, WebRTC, Canvas, Timing, and Intl fields, with verification code to check the applied fingerprint.
- `assets/file-download.go.tmpl` — Use when the user needs to download files through the browser. Covers `MustWaitDownload()`, downloading to specific directories, multiple file downloads, download progress tracking via CDP events, and auto-discovering downloadable links.
- `assets/screenshot-pdf.go.tmpl` — Use when the user needs to capture screenshots or generate PDFs. Covers viewport screenshots, full-page screenshots, element-specific screenshots, scroll screenshots, PDF generation with custom options (page size, margins, headers/footers), device emulation screenshots, batch screenshots, and screencast frame capture.

### Reference Documentation (references/)
- `references/fingerprint-detail.md` — Read when the user asks about fingerprint spoofing in detail. Contains documentation for all fingerprint fields (Navigator, Screen, WebGL, WebRTC, Canvas, Timing, Intl), common GPU profiles, consistency rules between fields, common detection vectors (webdriver, Chrome flags, CDP detection, plugins, window.chrome), and a complete production-ready stealth configuration example.
- `references/concurrency-patterns.md` — Read when the user needs to implement concurrent browser automation. Covers PagePool usage and cleanup, Incognito isolation patterns, Race() for branching UI with multiple real-world examples, and parallel scraping patterns (worker pool with channels, rate-limited scraping, fan-out/fan-in with errgroup).
