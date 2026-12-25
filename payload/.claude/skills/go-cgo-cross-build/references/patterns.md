# CGO Cross Build 模式细节

SKILL.md 设计拆分的完整命令与配置下沉于此。

## 交叉编译命令矩阵

CGO 交叉的核心是 `CGO_ENABLED=1` + 目标平台 `CC`。常见目标：

| 目标 | GOOS | GOARCH | CC(原生交叉) | CC(zig cc) |
|------|------|--------|-------------|-----------|
| Linux amd64 | linux | amd64 | gcc / x86_64-linux-gnu-gcc | zig cc -target x86_64-linux-gnu |
| Linux arm64 | linux | arm64 | aarch64-linux-gnu-gcc | zig cc -target aarch64-linux-gnu |
| Linux amd64(musl) | linux | amd64 | x86_64-linux-musl-gcc | zig cc -target x86_64-linux-musl |
| macOS amd64 | darwin | amd64 | o64-clang(osxcross) | zig cc -target x86_64-macos |
| macOS arm64 | darwin | arm64 | oa64-clang(osxcross) | zig cc -target aarch64-macos |
| Windows amd64 | windows | amd64 | x86_64-w64-mingw32-gcc | zig cc -target x86_64-windows-gnu |

基本命令：

```bash
CGO_ENABLED=1 GOOS=linux GOARCH=arm64 \
  CC=aarch64-linux-gnu-gcc \
  go build -o app-linux-arm64 ./cmd/app
```

## zig cc 作跨平台 C 编译器（推荐）

zig 自带多平台 libc，一个二进制覆盖所有目标，免装一堆交叉 gcc：

```bash
# 安装 zig 后
CGO_ENABLED=1 GOOS=linux GOARCH=arm64 \
  CC="zig cc -target aarch64-linux-gnu" \
  CXX="zig c++ -target aarch64-linux-gnu" \
  go build -o app ./cmd/app
```

目标三元组格式 `<arch>-<os>-<abi>`：`x86_64-linux-musl`、`aarch64-macos`、`x86_64-windows-gnu`。

## pkg-config 交叉

交叉时 pkg-config 必须指向目标平台库，否则链到主机库：

```bash
export PKG_CONFIG_PATH=/path/to/target/lib/pkgconfig
export PKG_CONFIG_SYSROOT_DIR=/path/to/target/sysroot
export PKG_CONFIG_LIBDIR=/path/to/target/lib/pkgconfig
```

## 静态链接（自包含二进制）

目标机不装 C 库也能跑：

```bash
# musl 静态（Linux，最干净）
CGO_ENABLED=1 CC="zig cc -target x86_64-linux-musl" \
  go build -ldflags '-linkmode external -extldflags "-static"' \
  -o app ./cmd/app
```

- glibc 静态链接有坑（NSS/dlopen 相关），优先 musl
- 静态链接需注意所链 C 库许可证（LGPL 动态 vs 静态义务不同）

## 构建标签隔离平台代码

```go
//go:build linux && cgo

package platform
// 仅 linux + cgo 时编译此文件
```

## GitHub Actions 多平台矩阵

```yaml
jobs:
  build:
    strategy:
      matrix:
        include:
          - { goos: linux,   goarch: amd64, target: x86_64-linux-musl }
          - { goos: linux,   goarch: arm64, target: aarch64-linux-musl }
          - { goos: windows, goarch: amd64, target: x86_64-windows-gnu }
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: goto-bus-stop/setup-zig@v2
      - uses: actions/setup-go@v5
        with: { go-version: '1.22' }
      - run: |
          CGO_ENABLED=1 GOOS=${{ matrix.goos }} GOARCH=${{ matrix.goarch }} \
            CC="zig cc -target ${{ matrix.target }}" \
            go build -o app-${{ matrix.goos }}-${{ matrix.goarch }} ./cmd/app
```

Docker buildx 多 arch：

```bash
docker buildx build --platform linux/amd64,linux/arm64 -t app:latest .
```

## 平台坑对照表

| 平台 | 坑 | 解法 |
|------|-----|------|
| Linux glibc | 高版本机编译，低版本机 `GLIBC_x.xx not found` | 静态链接 / musl / manylinux 低版本构建机 |
| Linux musl | 部分库依赖 glibc 特性 | 确认库支持 musl，或换 glibc + 低版本构建 |
| macOS | 交叉需 SDK 与 framework | osxcross 提供 SDK，或直接用 macOS runner |
| Windows | mingw-w64 vs MSVC ABI 差异、DLL 依赖 | 用 mingw-w64 工具链，随包分发 DLL |
| 通用 | CGO_ENABLED=0 静默丢 cgo | CI 显式 =1，构建后验证符号存在 |
