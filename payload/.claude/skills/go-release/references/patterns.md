# Go Release 模式细节

SKILL.md 设计拆分的完整配置块下沉于此，需要具体写法时复用。配置基于 GoReleaser v2。

## 版本变量落点

```go
// main.go —— 由 ldflags 注入，禁止硬编码
package main

var (
	version = "dev"     // -X main.version={{.Version}}
	commit  = "none"    // -X main.commit={{.Commit}}
	date    = "unknown" // -X main.date={{.Date}}
)

func main() {
	// 若用 cobra，可在 rootCmd.Version 输出 version/commit/date
}
```

## .goreleaser.yaml 完整例

```yaml
# 版本 2 结构（v1 无此字段，务必声明）
version: 2

# 构建前钩子：整理依赖、生成代码
before:
  hooks:
    - go mod tidy

# ① builds：编译矩阵
builds:
  - id: app
    main: ./cmd/app          # main 包位置，见 go-project-layout
    binary: app
    env:
      - CGO_ENABLED=0        # 纯 Go 交叉构建；CGO 项目见下方专章
    flags:
      - -trimpath            # 去除构建路径，提升可复现性
    # ② 版本注入：编译期变量
    ldflags:
      - -s -w                # 去符号表与调试信息，减小体积
      - -X main.version={{.Version}}
      - -X main.commit={{.Commit}}
      - -X main.date={{.Date}}
    goos:                    # ④ 多平台矩阵
      - linux
      - darwin
      - windows
    goarch:
      - amd64
      - arm64
    ignore:
      - goos: windows
        goarch: arm64        # 按需裁剪不需要的组合

# archives：打包格式
archives:
  - id: default
    formats: [tar.gz]        # v2 用 formats（复数）
    format_overrides:
      - goos: windows
        formats: [zip]       # Windows 用 zip
    name_template: >-
      {{ .ProjectName }}_{{ .Version }}_{{ .Os }}_{{ .Arch }}

# 校验和：签名的基础
checksum:
  name_template: 'checksums.txt'

# ③ changelog：基于 conventional commits
changelog:
  use: github               # 或 git（读本地 git log）
  sort: asc
  filters:
    exclude:                # 过滤噪声提交
      - '^docs:'
      - '^chore:'
      - '^test:'
      - 'Merge pull request'
  groups:                   # 按类型分组展示
    - title: Features
      regexp: '^feat'
      order: 0
    - title: Bug Fixes
      regexp: '^fix'
      order: 1
    - title: Others
      order: 999

# release：GitHub Release 行为
release:
  github:
    owner: your-org
    name: your-repo
  draft: false
  prerelease: auto          # tag 含 rc/beta 自动标记 prerelease

# ⑤ 分发：Homebrew tap
brews:
  - name: app
    repository:
      owner: your-org
      name: homebrew-tap    # 需预建 tap 仓库
    homepage: 'https://example.com'
    description: 'CLI tool'
    install: |
      bin.install "app"

# ⑤ 分发：nfpm（deb / rpm）
nfpms:
  - id: packages
    package_name: app
    formats:
      - deb
      - rpm
    maintainer: 'You <you@example.com>'
    description: 'CLI tool'
    bindir: /usr/bin

# ⑤ 分发：Docker 镜像
dockers:
  - image_templates:
      - 'ghcr.io/your-org/app:{{ .Version }}'
      - 'ghcr.io/your-org/app:latest'
    dockerfile: Dockerfile
    build_flag_templates:
      - '--platform=linux/amd64'

# ⑥ 签名：cosign 对 checksums 签名（keyless / OIDC）
signs:
  - cmd: cosign
    signature: '${artifact}.sig'
    certificate: '${artifact}.pem'
    args:
      - sign-blob
      - '--output-signature=${signature}'
      - '--output-certificate=${certificate}'
      - '${artifact}'
      - '--yes'
    artifacts: checksum      # 只签 checksums.txt，即间接覆盖全产物
    output: true

# ⑥ SBOM：syft 生成软件物料清单
sboms:
  - artifacts: archive
    documents:
      - '${artifact}.sbom.json'
```

## CGO 交叉的 GoReleaser 配置

纯 Go 用 `CGO_ENABLED=0` 即可跨平台。CGO 项目必须按目标平台指定交叉编译器（`CC`），
工具链选型与 sysroot 细节见 `go-cgo-cross-build`。

```yaml
builds:
  - id: app-cgo
    main: ./cmd/app
    env:
      - CGO_ENABLED=1
      # 用 zig 作为交叉编译器（无需为每平台装 gcc）
      - >-
        {{- if eq .Os "linux" }}{{- if eq .Arch "amd64" }}CC=zig cc -target x86_64-linux-gnu{{- end }}
        {{- if eq .Arch "arm64" }}CC=zig cc -target aarch64-linux-gnu{{- end }}{{- end }}
    flags:
      - -trimpath
    ldflags:
      - -s -w
      - -X main.version={{.Version}}
    goos: [linux]
    goarch: [amd64, arm64]
```

## 常用命令

```bash
goreleaser check                 # 校验配置合法性
goreleaser release --snapshot --clean   # 本地干跑，不推 tag、不发布
goreleaser release --clean       # 正式发布（需已打 tag + GITHUB_TOKEN）
cosign verify-blob \
  --certificate checksums.txt.pem \
  --signature checksums.txt.sig checksums.txt   # 验证签名
```
