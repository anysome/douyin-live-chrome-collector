# CGO Cross Build 示例与参考

## 典型触发语句

- "我的 CGO 项目怎么交叉编译到 arm64？"
- "用了 sqlite 的 Go 程序，Linux 上编译能在别的机器跑吗？"
- "GitHub Actions 怎么给 CGO 项目出多平台包？"
- "CGO 静态链接怎么做，目标机不想装 C 库"
- "zig cc 交叉编译 CGO"

## 推荐输入信息

- 目标平台矩阵（GOOS×GOARCH）
- 依赖的 C 库（是否有 pkg-config、是否支持 musl）
- 是否需要静态链接（目标机环境是否可控）
- CI 系统（GitHub Actions / GitLab / 本地 Docker）

## 示例输出骨架

```text
【目标矩阵】linux/amd64, linux/arm64, darwin/arm64
【工具链】zig cc（一命令覆盖三目标）
【CGO 配置】CGO_ENABLED=1 + CC="zig cc -target ..." + pkg-config sysroot
【链接方式】musl 静态（Linux 自包含）
【CI】GitHub Actions matrix + setup-zig
【验证】QEMU 跑 arm64 产物 + ldd 确认无外部依赖
```

## 常见误区

- **CGO_ENABLED=0 交叉**：以为交叉成功，其实静默丢了所有 cgo 代码，运行时功能缺失 → 显式 `=1` + 配 `CC`
- **用主机 pkg-config**：链到主机库版本，目标机跑不了 → `PKG_CONFIG_SYSROOT_DIR` 指向目标
- **glibc 动态链接发布**：新系统编译、老系统 GLIBC 版本不够 → musl 静态或 manylinux 低版本构建
- **macOS 交叉没 SDK**：找不到系统头/framework → osxcross，或直接用 macOS runner
- **静态链接忽略许可证**：LGPL 库静态链接有额外义务 → 确认许可证，必要时改动态链接
