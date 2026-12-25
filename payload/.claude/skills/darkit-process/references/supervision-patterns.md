# Supervision patterns

## Dependency-ordered startup

Use manager dependencies when one process must start after another.

```go
manager := process.NewManager()

_, _ = manager.NewProcess(
    process.WithName("db"),
    process.WithCommand("postgres"),
    process.WithStartSecs(5),
)
_, _ = manager.NewProcess(
    process.WithName("api"),
    process.WithCommand("./api"),
    process.WithStartSecs(2),
)

if err := manager.AddDependency("api", "db"); err != nil {
    return err
}
if err := manager.StartAllProcessesInOrder(true); err != nil {
    return err
}
```

Stop a dependency and its dependents:

```go
if errs := manager.StopProcessWithDependents("db", true); len(errs) > 0 {
    return errors.Join(errs...)
}
```

## Restart strategies

```go
process.WithAutoReStart(process.AutoReStartUnexpected) // restart only on abnormal exit
process.WithAutoReStart(process.AutoReStartTrue)       // always restart
process.WithAutoReStart(process.AutoReStartFalse)      // never restart
```

Use retry controls:

```go
process.WithStartRetries(3)
process.WithRestartPause(2)
process.WithExitCodes(0)
```

## Restart budget and quarantine

If configured with restart budgets, the process can enter `process.Quarantined`. A quarantined process requires explicit intervention and should not be auto-restored blindly.

Check states:

```go
switch proc.GetState() {
case process.Running:
    // healthy lifecycle state; still check health result if configured
case process.Backoff:
    // waiting for retry
case process.Fatal:
    // startup failed or retry limit reached
case process.Quarantined:
    // restart budget exhausted; manual handling recommended
}
```

## Health checks

HTTP health check:

```go
checker, err := process.NewHTTPHealthChecker("http://127.0.0.1:8080/health", 3*time.Second)
if err != nil {
    return err
}
proc.SetHealthCheck(&process.HealthCheckConfig{
    Checker:       checker,
    Interval:      10 * time.Second,
    Timeout:       3 * time.Second,
    FailThreshold: 3,
})
```

TCP health check:

```go
checker := process.NewTCPHealthChecker("127.0.0.1:5432", 3*time.Second)
proc.SetHealthCheck(&process.HealthCheckConfig{Checker: checker, Interval: 10 * time.Second})
```

Command health check:

```go
checker := process.NewCommandHealthChecker("/usr/local/bin/check-worker", nil, 5*time.Second)
proc.SetHealthCheck(&process.HealthCheckConfig{Checker: checker, Interval: 30 * time.Second})
```

## Persist and restore desired state

```go
manager := process.NewManager(process.WithStateFile("/var/lib/myapp/process-state.json"))

// after creating processes with the same names:
if err := manager.Restore(); err != nil {
    return err
}

// during shutdown or after changes:
if err := manager.Save(); err != nil {
    return err
}
```

Restore starts processes whose persisted desired state is `Running`, except quarantined snapshots are kept stopped.
