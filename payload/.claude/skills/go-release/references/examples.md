# Go Release 示例与参考

## 典型触发语句

- “帮吾用 GoReleaser 给这个 CLI 配一版发布流程。”
- “release 时把 version、commit、date 用 ldflags 注入进去。”
- “想要多平台构建 + Homebrew tap + deb/rpm 一起发。”
- “给发布产物加 cosign 签名和 SBOM。”
- “这个 CGO 项目怎么在 GoReleaser 里做交叉发布？”

## 推荐输入信息

开始执行前，最好提供：

- 目标平台矩阵：goos/goarch（linux/darwin/windows × amd64/arm64）
- 分发渠道：GitHub Release / Homebrew tap / nfpm(deb/rpm) / ko 或 Docker 镜像
- 是否 CGO：纯 Go 走 `CGO_ENABLED=0`；CGO 需交叉工具链（见 `go-cgo-cross-build`）
- 版本变量落点：main 包变量名，或 `internal/version`
- 是否需要签名与 SBOM：cosign / syft
- CI 触发方式：tag 推送触发还是手动 dispatch

## 示例输出骨架

```markdown
【配置】.goreleaser.yaml
- version: 2
- builds: CGO_ENABLED=0, trimpath, ldflags 注入
- archives: tar.gz（windows zip）
- release: github owner/repo, prerelease auto

【版本注入】
- -X main.version={{.Version}}
- -X main.commit={{.Commit}}
- -X main.date={{.Date}}

【changelog】
- feat → Features, fix → Bug Fixes
- 过滤 docs/chore/test

【多平台】
- linux/darwin/windows × amd64/arm64

【分发】
- GitHub Release + Homebrew tap + nfpm(deb/rpm)

【签名与 SBOM】
- cosign 签 checksums.txt
- syft 生成 SBOM

【验证】
- goreleaser check
- goreleaser release --snapshot --clean
```

## 常见误区

- **version 硬编码**：直接在源码写死版本号，产物无法回溯到 commit/tag，必须用 ldflags 注入。
- **CGO 交叉漏配 CC**：CGO 项目沿用 `CGO_ENABLED=0` 或不指定交叉 `CC`，交叉构建当场报错——按平台配 `CC`，参见 `go-cgo-cross-build`。
- **tag 不规范**：tag 不是语义化 `vX.Y.Z`，GoReleaser 直接拒绝或版本模板错乱；发布前先打规范 tag。
- **v1/v2 配置混用**：GoReleaser v2 的 `archives.formats`（复数）、`version: 2` 字段与 v1 不同，照抄旧配置会校验失败。
- **只发不签**：产物没有 checksums、cosign 签名与 SBOM，供应链无法验证——signs 挂到 checksum 即可间接覆盖全产物。
```
