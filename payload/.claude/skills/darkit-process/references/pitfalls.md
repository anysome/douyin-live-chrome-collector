# Common pitfalls

## Public API shape

Wrong:

```go
if err := proc.Start(true); err != nil { ... }
if proc.IsRunning() { ... }
```

Right:

```go
proc.Start(true)
if proc.GetState() != process.Running || proc.Pid() <= 0 {
    return fmt.Errorf("process not running: %s", proc.GetStatus())
}
```

For error-returning orchestration, use Manager:

```go
if _, err := manager.StartProcess("api", true); err != nil {
    return err
}
if _, err := manager.StopProcess("api", true); err != nil {
    return err
}
```

## Dependencies

Wrong:

```go
process.WithDependencies("db")
manager.StartAllProcessesByDependencies(true)
```

Right:

```go
_ = manager.AddDependency("api", "db")
_ = manager.StartAllProcessesInOrder(true)
```

## Stop all

Wrong:

```go
manager.StopAll()
```

Right:

```go
if errs := manager.StopAllProcesses(); len(errs) > 0 {
    return errors.Join(errs...)
}
```

## StartSecs for short-lived commands

If the command exits before `StartSecs`, it can be treated as failed/backoff. For tests or short commands, use:

```go
process.WithStartSecs(0)
```

## Health check URLs

HTTP health checks only accept `http` and `https` URLs. `file://`, `ftp://`, and similar schemes are rejected.

## Logs

Make sure log directories exist before starting the process. Use `os.DevNull` or null-device-compatible paths in tests when logs are not needed.

## Docs versus shipped code

If repo docs mention SSE/MQTT, treat those sections as future design unless corresponding packages and examples exist in the code tree.
