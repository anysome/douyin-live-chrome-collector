---
name: darkit-process
description: "Third-party integration guide for the Go module cnb.cool/svn/process. Use when a project wants to import and use this process management module to create child processes, supervise lifecycle, configure restart policies, run health checks, manage dependencies, apply config-driven hot reload, expose HTTP control APIs, persist/restore process state, or validate cross-platform behavior on Linux, macOS, and Windows."
license: MIT
user-invocable: true
disable-model-invocation: false
---

# darkit-process

Use this skill to help an external Go project quickly understand and integrate `cnb.cool/svn/process`.

## Quick integration path

1. Add the module:

```bash
go get cnb.cool/svn/process
```

2. Start with the smallest working supervisor:

```go
package main

import (
    "log"

    process "cnb.cool/svn/process"
)

func main() {
    manager := process.NewManager()

    proc, err := manager.NewProcess(
        process.WithName("worker"),
        process.WithCommand("sleep"),
        process.WithArgs("60"),
        process.WithStartSecs(0),
        process.WithAutoReStart(process.AutoReStartUnexpected),
    )
    if err != nil {
        log.Fatal(err)
    }

    proc.Start(true)
    defer proc.Stop(true)

    log.Printf("state=%s pid=%d", proc.GetState(), proc.Pid())
}
```

3. Use `Manager` for production orchestration, not ad-hoc `Process` globals.
4. Observe start/stop outcomes through `GetState`, `GetStatus`, `Pid`, `GetProcessInfo`, `Metrics`, and Manager/control errors.

## Read references by use case

- **Basic process lifecycle**: read `references/basic-lifecycle.md`.
- **Dependencies, restart, health checks, and state restore**: read `references/supervision-patterns.md`.
- **Config-file driven integration**: read `references/config-integration.md`.
- **HTTP control API integration**: read `references/http-control-api.md`.
- **OS/platform compatibility**: read `references/platform-compatibility.md`.
- **Common pitfalls and migration notes**: read `references/pitfalls.md`.

## Integration rules

- Use `process.NewManager()` as the integration root.
- Use `Manager.NewProcess(...)` when the process should be managed, queried, controlled, or dependency-ordered.
- Use `Process.Start(wait bool)` and `Process.Stop(wait bool)` for direct lifecycle operations; these public methods intentionally return no error.
- Use `Manager.StartProcess` / `Manager.StopProcess` when caller code needs an error-returning orchestration API.
- Use `GetState() == process.Running && Pid() > 0` to check public running state.
- Configure `WithStartSecs(0)` for commands that should be considered started immediately after `cmd.Start()` succeeds.
- Validate option slices with `process.ValidateCreateOptionsForPlatform(runtime.GOOS, opts...)`; validate loaded config files with `cfg.ValidateForPlatform(runtime.GOOS)`.

## Do not assume

- No public `Process.IsRunning()` method.
- No `WithDependencies(...)`; add dependencies with `Manager.AddDependency(child, parent)` or config `depends_on`.
- No `StartAllProcessesByDependencies`; use `StartAllProcessesInOrder`.
- No `StopAll`; use `StopAllProcesses`.
- Current implemented control transport is `control/httpapi`; SSE/MQTT are not shipped APIs in this module.
