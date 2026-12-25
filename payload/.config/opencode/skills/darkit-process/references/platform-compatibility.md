# Platform compatibility

## Supported OS behavior

The module contains platform-specific implementations for Linux, macOS, and Windows.

- Linux: strongest support for resource limits and runtime usage.
- macOS: supports process management and user switching; resource limits are constrained by platform behavior.
- Windows: uses Windows-specific process termination helpers and limited signal semantics.

## Resource limits

Linux-oriented resource options:

```go
process.WithCPUTimeLimit(60)
process.WithMemoryLimit(512 * 1024 * 1024)
process.WithOpenFilesLimit(1024)
process.WithCoreDumpSize(0)
```

Always validate platform-sensitive options:

```go
if err := process.ValidateCreateOptionsForPlatform(runtime.GOOS, opts...); err != nil {
    return err
}
```

For config files:

```go
if err := cfg.ValidateForPlatform(runtime.GOOS); err != nil {
    return err
}
```

## Build targets used by this repo

The repository Makefile validates these targets:

- Linux: `amd64`, `arm64`, `arm`
- Windows: `amd64`, `arm64`
- Darwin/macOS: `amd64`, `arm64`

FreeBSD is not part of the current build matrix.

## Stop signals

- Unix-like systems use OS signals.
- Windows termination uses `taskkill` helpers internally.
- Avoid relying on Unix-only signals in portable configs.
