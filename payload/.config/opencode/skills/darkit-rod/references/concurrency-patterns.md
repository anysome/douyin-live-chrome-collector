# Concurrency Patterns — Detailed Guide

## Overview

Rod provides several concurrency primitives for parallel browser automation. This guide covers PagePool for bounded concurrency, Incognito isolation for session separation, Race() for branching UI flows, and patterns for parallel scraping.

---

## 1. PagePool — Bounded Concurrent Pages

### What It Does

`rod.NewPagePool(n)` creates a pool that limits the number of pages active at any time to `n`. This prevents resource exhaustion when scraping many pages in parallel.

### Basic Usage

```go
pool := rod.NewPagePool(5) // max 5 concurrent pages

// Get a page from the pool (blocks if pool is exhausted)
page := pool.MustGet(func() *rod.Page {
    // Factory function: creates a new page when pool needs one.
    // Use Incognito for isolation.
    return browser.MustIncognito().MustPage("about:blank")
})

// ... use page ...

// Return page to the pool
pool.Put(page)
```

### Cleanup

Always clean up pages when done to prevent zombie processes:

```go
pool.Cleanup(func(p *rod.Page) {
    p.MustClose()
})
```

### Complete Parallel Scraper Pattern

```go
func scrapeConcurrent(browser *rod.Browser, urls []string) {
    pool := rod.NewPagePool(3)
    defer pool.Cleanup(func(p *rod.Page) { p.MustClose() })

    var wg sync.WaitGroup
    var mu sync.Mutex
    var results []string

    for _, url := range urls {
        wg.Add(1)
        go func(u string) {
            defer wg.Done()

            page := pool.MustGet(func() *rod.Page {
                return browser.MustIncognito().MustPage(u)
            })
            defer pool.Put(page)

            page.MustWaitStable()
            text := page.MustElement("h1").MustText()

            mu.Lock()
            results = append(results, text)
            mu.Unlock()
        }(url)
    }

    wg.Wait()
    fmt.Printf("Scraped %d pages: %v\n", len(results), results)
}
```

### When to Use PagePool

- Scraping 10+ pages in parallel
- Want to limit memory/CPU usage
- Pages are independent (no shared state)
- Need to control concurrency level

### When NOT to Use PagePool

- Sequential page navigation
- Pages share state (cookies, localStorage)
- Only a few pages total (< 5)

---

## 2. Incognito Isolation

### What It Does

`browser.MustIncognito()` creates an incognito browser context with:
- Separate cookie jar
- Separate localStorage/sessionStorage
- Separate cache
- Isolated network identity

### Why Use It

Without incognito, all pages share the same browser context. This means:
- Logging in on one page logs you in on all pages
- Cookies from site A are sent to site B
- Cache from one page affects another

With incognito, each context is completely isolated.

### Pattern: One Incognito Per Task

```go
// Each worker gets its own incognito context
for i := 0; i < numWorkers; i++ {
    go func(workerID int) {
        incognito := browser.MustIncognito()
        defer incognito.MustClose() // closes the incognito context

        page := incognito.MustPage("https://example.com")
        defer page.MustClose()

        // This page has its own cookies, localStorage, etc.
        page.MustElement("#username").MustInput(fmt.Sprintf("user%d", workerID))
        page.MustElement("#password").MustInput("password")
        page.MustElement("#login").MustClick()

        // ... do work ...
    }(i)
}
```

### Pattern: Incognito + PagePool

```go
// Create an incognito context, then use PagePool within it
incognito := browser.MustIncognito()
defer incognito.MustClose()

pool := rod.NewPagePool(3)
defer pool.Cleanup(func(p *rod.Page) { p.MustClose() })

page := pool.MustGet(func() *rod.Page {
    return incognito.MustPage("about:blank")
})
// All pages in this pool share the same incognito context
// (same cookies, same session) but are isolated from the main browser
```

### Combining PagePool + Incognito

```go
// For maximum isolation: each pool slot gets its own incognito context
pool := rod.NewPagePool(3)
defer pool.Cleanup(func(p *rod.Page) {
    // The incognito context is closed when its page is closed
    // because MustClose on a page in an incognito context is sufficient
    p.MustClose()
})

page := pool.MustGet(func() *rod.Page {
    // Each new page gets a fresh incognito context
    return browser.MustIncognito().MustPage("about:blank")
})
```

---

## 3. Race() — Branching UI Outcomes

### What It Does

`page.Race()` waits for the first matching element among multiple selectors and executes the corresponding handler. This is essential for UI flows with branching outcomes (success vs. error, different states, etc.).

### Basic Pattern: Two Outcomes

```go
// After clicking submit, either success message or error message appears
el := page.Race().
    Element(".success-message").MustHandle(func(e *rod.Element) {
        fmt.Println("Success:", e.MustText())
    }).
    Element(".error-message").MustHandle(func(e *rod.Element) {
        fmt.Println("Error:", e.MustText())
    }).
    MustDo()
```

### Pattern: Multiple Outcomes

```go
el := page.Race().
    Element(".success-toast").MustHandle(func(e *rod.Element) {
        log.Println("Action succeeded")
    }).
    Element(".error-dialog").MustHandle(func(e *rod.Element) {
        log.Println("Error occurred:", e.MustText())
    }).
    Element(".captcha-challenge").MustHandle(func(e *rod.Element) {
        log.Println("CAPTCHA detected — need manual intervention")
    }).
    Element(".loading-spinner").MustHandle(func(e *rod.Element) {
        log.Println("Still loading...")
        // Re-trigger the race after more waiting
        page.Sleep(2 * time.Second)
        el2 := page.Race().
            Element(".success-toast").
            Element(".error-dialog").
            MustDo()
        _ = el2
    }).
    MustDo()
```

### Pattern: With Timeout

```go
el := page.Timeout(30 * time.Second).Race().
    Element("#dashboard").
    Element("#login-form").
    Element("#error-page").
    MustDo()
```

### Pattern: Navigation vs. Element

```go
// Race between a page navigation and an element appearing
el := page.Race().
    Element("#modal-dialog").MustHandle(func(e *rod.Element) {
        // Modal appeared — handle it
        e.MustElement(".close-btn").MustClick()
    }).
    MustHandle(func(e *rod.Element) {
        // Default handler if no specific match
        log.Println("Unexpected state:", e.MustText())
    }).
    MustDo()
```

### Real-World Example: Login Flow

```go
page.MustElement("#email").MustInput(user.Email)
page.MustElement("#password").MustInput(user.Password)
page.MustElement("#login-btn").MustClick()

// After clicking login, one of these will appear:
result := page.Timeout(15 * time.Second).Race().
    Element(".dashboard").MustHandle(func(e *rod.Element) {
        // Logged in successfully — redirected to dashboard
        return "success"
    }).
    Element(".two-factor-input").MustHandle(func(e *rod.Element) {
        // 2FA required
        return "2fa_required"
    }).
    Element(".login-error").MustHandle(func(e *rod.Element) {
        // Invalid credentials
        return "error:" + e.MustText()
    }).
    Element("#account-locked").MustHandle(func(e *rod.Element) {
        // Account is locked
        return "locked"
    }).
    MustDo()

// Note: Race().MustDo() returns the matched Element, not the handler result.
// Use closures with channels or variables to communicate results:
var outcome string
page.Timeout(15 * time.Second).Race().
    Element(".dashboard").MustHandle(func(e *rod.Element) {
        outcome = "success"
    }).
    Element(".login-error").MustHandle(func(e *rod.Element) {
        outcome = "error"
    }).
    MustDo()
fmt.Println("Login result:", outcome)
```

---

## 4. Parallel Scraping Patterns

### Pattern: Worker Pool with Channels

```go
func parallelScrape(browser *rod.Browser, urls []string, workers int) [][]string {
    jobs := make(chan string, len(urls))
    results := make(chan []string, len(urls))

    // Start workers
    var wg sync.WaitGroup
    for w := 0; w < workers; w++ {
        wg.Add(1)
        go func() {
            defer wg.Done()
            for url := range jobs {
                page := browser.MustIncognito().MustPage(url)
                page.MustWaitStable()

                var items []string
                els := page.MustElements(".item")
                for _, el := range els {
                    items = append(items, el.MustText())
                }
                page.MustClose()

                results <- items
            }
        }()
    }

    // Send jobs
    for _, url := range urls {
        jobs <- url
    }
    close(jobs)

    // Wait and collect
    go func() {
        wg.Wait()
        close(results)
    }()

    var allResults [][]string
    for result := range results {
        allResults = append(allResults, result)
    }
    return allResults
}
```

### Pattern: Rate-Limited Scraping

```go
import "golang.org/x/time/rate"

func rateLimitedScrape(browser *rod.Browser, urls []string) {
    limiter := rate.NewLimiter(rate.Every(time.Second), 2) // 2 requests/second

    for _, url := range urls {
        if err := limiter.Wait(context.Background()); err != nil {
            break
        }

        page := browser.MustIncognito().MustPage(url)
        page.MustWaitStable()
        // ... scrape ...
        page.MustClose()
    }
}
```

### Pattern: Fan-Out, Fan-In with errgroup

```go
import "golang.org/x/sync/errgroup"

func fanOutScrape(browser *rod.Browser, urls []string) error {
    pool := rod.NewPagePool(5)
    defer pool.Cleanup(func(p *rod.Page) { p.MustClose() })

    g, ctx := errgroup.WithContext(context.Background())
    results := make(map[string]string)
    var mu sync.Mutex

    sem := make(chan struct{}, 5) // semaphore for concurrency limit

    for _, url := range urls {
        url := url
        g.Go(func() error {
            select {
            case <-ctx.Done():
                return ctx.Err()
            case sem <- struct{}{}:
                defer func() { <-sem }()

                page := pool.MustGet(func() *rod.Page {
                    return browser.MustIncognito().MustPage(url)
                })
                defer pool.Put(page)

                page.MustWaitStable()
                text := page.MustElement("h1").MustText()

                mu.Lock()
                results[url] = text
                mu.Unlock()
                return nil
            }
        })
    }

    return g.Wait()
}
```

---

## Best Practices

1. **Always use `Incognito()` for parallel scraping** — prevents cookie/session leakage between pages
2. **Set a reasonable pool size** — 3-5 is usually optimal. Too many pages cause Chrome to slow down
3. **Always defer cleanup** — `pool.Cleanup()` and `browser.MustClose()` prevent zombie processes
4. **Use `Race()` for unpredictable UI** — never assume a specific outcome after an action
5. **Combine with `Timeout()`** — prevent indefinite waits when elements never appear
6. **Handle errors in goroutines** — use `errgroup` or channels to propagate errors from workers
7. **Respect rate limits** — use a rate limiter to avoid getting blocked by the target site
