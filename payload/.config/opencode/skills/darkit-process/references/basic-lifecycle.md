# Basic lifecycle integration

## Install

```bash
go get cnb.cool/svn/process
```

## Create a managed process

```go
manager := process.NewManager()

proc, err := manager.NewProcess(
    process.WithName("api"),
    process.WithCommand("./api-server"),
    process.WithArgs("--addr", ":8080"),
    process.WithDirectory("/opt/myapp"),
    process.WithStdoutLog("/var/log/myapp/api.stdout.log", "50MB"),
    process.WithStderrLog("/var/log/myapp/api.stderr.log", "50MB"),
    process.WithStartSecs(3),
    process.WithAutoReStart(process.AutoReStartUnexpected),
)
if err != nil {
    return err
}

proc.Start(true)
```

## Stop a process

```go
proc.Stop(true)
```

For error-returning stop behavior, call through the manager:

```go
if _, err := manager.StopProcess("api", true); err != nil {
    return err
}
```

## Query status

```go
state := proc.GetState()
pid := proc.Pid()
status := proc.GetStatus()
info := proc.GetProcessInfo()
metrics := proc.Metrics()

running := state == process.Running && pid > 0
```

## Start/stop API semantics

- `Process.Start(wait bool)` does not return an error.
- `Process.Stop(wait bool)` does not return an error.
- Use Manager methods when your application needs orchestration errors.
- `wait=true` waits for the lifecycle checkpoint, not for the child process to exit.

## Common options

```go
process.WithName("worker")
process.WithCommand("python3")
process.WithArgs("worker.py", "--queue", "default")
process.WithDirectory("/srv/app")
process.WithEnvironment(map[string]string{"APP_ENV": "prod"})
process.WithAutoStart(true)
process.WithAutoReStart(process.AutoReStartUnexpected)
process.WithStartSecs(5)
process.WithStartRetries(3)
process.WithRestartPause(2)
process.WithExitCodes(0)
process.WithStopSignal("TERM", "INT")
process.WithStopWaitSecs(10)
process.WithKillWaitSecs(2)
```
