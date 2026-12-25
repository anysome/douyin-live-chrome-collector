# Config-file integration

Use `cnb.cool/svn/process/config` when the host application wants YAML/JSON-driven process definitions and hot reload.

## YAML example

```yaml
processes:
  - name: api
    command: ./api-server
    args: ["--addr", ":8080"]
    directory: /opt/myapp
    auto_start: true
    auto_restart: unexpected
    start_secs: 3
    start_retries: 3
    environment:
      APP_ENV: prod
    health_check:
      type: http
      http_url: http://127.0.0.1:8080/health
      interval: 10
      timeout: 3
      fail_threshold: 3

  - name: worker
    command: ./worker
    auto_start: true
    auto_restart: unexpected
    depends_on:
      - name: api
        condition: running
        timeout: 30
```

## Load and apply

```go
import (
    "runtime"

    process "cnb.cool/svn/process"
    processconfig "cnb.cool/svn/process/config"
)

manager := process.NewManager()

cfg, err := processconfig.Load("processes.yaml")
if err != nil {
    return err
}
if err := cfg.ValidateForPlatform(runtime.GOOS); err != nil {
    return err
}

configManager, err := processconfig.NewManager(manager, "processes.yaml", processconfig.ApplyStrategyRestart)
if err != nil {
    return err
}
defer configManager.Stop()

configManager.Start()
```

## Apply strategies

- `ApplyStrategyRestart`: restart affected processes to apply config changes. Stop failures keep old processes in place; replacement failures roll back old process and dependencies.
- `ApplyStrategyReload`: apply runtime-mutable fields such as health checks where supported.
- `ApplyStrategyManual`: load config but do not auto-apply process changes.

## Platform validation

Call `ValidateForPlatform(runtime.GOOS)` before deployment when configs may include user switching or resource limits.

## Dependency config

`depends_on` accepts strings or objects. Prefer objects when the caller needs a condition or timeout:

```yaml
depends_on:
  - name: database
    condition: healthy
    timeout: 60
```
