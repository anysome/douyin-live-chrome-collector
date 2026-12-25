# HTTP control API integration

Use `control/httpapi` when the host app wants to expose process management over HTTP.

## Basic embedded handler

```go
import (
    "net/http"

    process "cnb.cool/svn/process"
    "cnb.cool/svn/process/control/httpapi"
)

manager := process.NewManager()
handler := httpapi.NewHandler(manager)

if err := http.ListenAndServe(":9090", handler); err != nil {
    return err
}
```

## Managed HTTP server

```go
import "context"

manager := process.NewManager()
server := httpapi.NewServer(manager, ":9090")

if err := server.Start(); err != nil {
    return err
}
defer server.Shutdown(context.Background())
```

## Main endpoints

- `GET /api/v1/processes`
- `POST /api/v1/processes`
- `GET /api/v1/processes/{name}`
- `POST /api/v1/processes/{name}/start`
- `POST /api/v1/processes/{name}/stop`
- `POST /api/v1/processes/{name}/restart`
- `DELETE /api/v1/processes/{name}`
- `GET /api/v1/processes/{name}/metrics`
- `GET /api/v1/status`
- `GET /api/v1/health`
- `GET /api/v1/operations/{id}`

OpenAPI file in this repo: `control/httpapi/openapi.json`.

## Async behavior

Start/restart/create-auto-start/delete operations may return `202 Accepted` with an operation ID. Clients should poll the operation endpoint and then fetch the process endpoint for final state.

## Middleware

```go
handler := httpapi.NewHandler(
    manager,
    httpapi.WithMiddleware(myMiddleware),
)
```

## Transport boundary

The protocol-neutral logic lives in `control`. Current shipped transport is HTTP. Do not promise SSE/MQTT unless the host project implements those separately.
