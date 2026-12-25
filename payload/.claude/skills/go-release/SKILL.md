---
name: go-release
description: Go 发布打包模板。覆盖 GoReleaser、版本注入(ldflags)、changelog、多平台构建、分发(Homebrew/nfpm/Docker)、签名(cosign)、SBOM。当用户提到 Go 发布、GoReleaser、ldflags 版本注入、changelog、Homebrew tap、nfpm、ko、cosign 签名、多平台发布时路由到此。
license: MIT
user-invocable: false
disable-model-invocation: false
---

# 符箓模板 · Go Release

## 适用场景

| 场景 | 触发词 | 目标 |
|------|--------|------|
| CLI/服务发布 | GoReleaser、release、tag | 一条命令从 tag 到多平台产物 |
| 多平台分发 | Homebrew、nfpm、deb/rpm、Docker | 覆盖包管理器与镜像分发渠道 |
| 自动化 release | CI release、changelog、SBOM | tag 触发全自动构建、变更日志、签名 |

## 核心原则

```yaml
版本可追溯:
  - 版本/commit/date 用 ldflags -X 注入，禁止硬编码
  - 单一 tag 驱动所有产物，语义化版本(vX.Y.Z)
构建可复现:
  - CGO_ENABLED、GOFLAGS、trimpath 显式固定
  - 交叉构建工具链锁定（CGO 见 go-cgo-cross-build）
分发自动化:
  - GitHub Release、Homebrew、nfpm、Docker 由配置声明式产出
产物可验证:
  - cosign 签名 + SBOM(syft) 随产物发布，校验和(checksums)必备
```

## Go 版本注意

- 纯 Go 项目 `CGO_ENABLED=0` 交叉构建零成本；CGO 项目 release 需交叉工具链（zig cc 或对应 CC），详见 `go-cgo-cross-build`。
- GoReleaser v2 配置结构与 v1 有差异，`version: 2` 字段必写。

## 协同技能

- `go-cgo-cross-build`：CGO 交叉编译时的 release 构建、CC/CXX 与 sysroot 配置
- `go-project-layout`：main 包位置、版本变量落点、`internal/version` 组织

## 标准 workflow

```text
1. 配 .goreleaser.yaml（builds / archives / release）
2. 版本注入：ldflags -X main.version/commit/date
3. changelog：conventional commits 自动分组生成
4. 多平台构建：goos/goarch 矩阵（CGO 交叉另配）
5. 分发渠道：GitHub Release / Homebrew tap / nfpm / ko
6. 签名与 SBOM：cosign 签名 + syft 生成
```

## 设计拆分

问题清单如下，完整配置与代码下沉 [references/patterns.md](references/patterns.md)。

1. **GoReleaser 配置**：`builds`（编译矩阵）、`archives`（打包格式）、`release`（GitHub Release 行为）。
2. **版本注入**：`ldflags` 用 `-X main.version={{.Version}}`、`.Commit`、`.Date` 注入编译期变量。
3. **changelog**：基于 conventional commits，按 feat/fix/其它分组，过滤 chore/docs 噪声。
4. **多平台**：`goos`/`goarch` 矩阵；CGO 需按平台指定 `CC`，结合 `go-cgo-cross-build`。
5. **分发**：GitHub Release（默认）、Homebrew tap（`brews`）、nfpm deb/rpm（`nfpms`）、ko/Docker 镜像（`dockers`/`ko`）。
6. **签名与 SBOM**：`signs` 挂 cosign 对 checksums 签名，`sboms` 用 syft 生成。

## 检查清单

- [ ] `.goreleaser.yaml` 含 `version: 2`，`builds`/`archives`/`release` 齐全
- [ ] ldflags 注入 version/commit/date，`goreleaser check` 通过
- [ ] changelog 分组与过滤规则已配
- [ ] 多平台矩阵覆盖目标 goos/goarch；CGO 项目已配交叉 CC
- [ ] 分发渠道（Release/Homebrew/nfpm/Docker）按需启用
- [ ] cosign 签名 + SBOM 已挂，checksums 产出并被签名

## 常见病灶

| 病灶 | 风险 | 修正方式 |
|------|------|----------|
| version 硬编码 | 产物无法追溯来源 | 改用 ldflags -X 注入 |
| CGO 交叉漏配 CC | 交叉构建直接失败 | 按平台指定 CC，见 `go-cgo-cross-build` |
| tag 不规范 | GoReleaser 拒绝或版本错乱 | 语义化 vX.Y.Z，`goreleaser release` 前打 tag |
| 未签名/无 SBOM | 供应链不可验证 | 配 cosign signs + syft sboms |

## 输出模板

```text
【配置】.goreleaser.yaml：builds / archives / release
【版本】ldflags -X main.version/commit/date
【变更】changelog 分组与过滤
【平台】goos/goarch 矩阵（CGO 交叉标注）
【分发】Release / Homebrew / nfpm / Docker
【验证】goreleaser check → release --snapshot → cosign verify
```
