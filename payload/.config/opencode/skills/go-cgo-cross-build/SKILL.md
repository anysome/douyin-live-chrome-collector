---
name: go-cgo-cross-build
description: Go CGO 跨平台构建模板。覆盖 CGO_ENABLED/CC/CXX 交叉工具链、zig cc、pkg-config 交叉配置、构建标签、静态链接、CI 矩阵、常见平台坑。当用户提到 CGO 交叉编译、cross compile、zig cc、CGO 静态链接、CGO CI、CC 工具链、musl 时路由到此。
license: MIT
user-invocable: false
disable-model-invocation: false
---

# 符箓模板 · Go CGO Cross Build

CGO 跨平台构建：交叉编译、静态链接、CI 打包。CGO 基础走 `go-cgo-development`，自写 C/C++ 封装走 `go-cgo-c-binding`。

## 适用场景

| 场景 | 触发词 | 目标 |
|------|--------|------|
| CGO 交叉编译 | cross compile、GOOS/GOARCH + cgo | 一处构建多平台产物 |
| 静态链接发布 | -static、musl、自包含二进制 | 目标机无需装 C 库即可运行 |
| 多平台 CI | GitHub Actions、buildx、matrix | 自动产出各平台包 |

## 核心原则

```yaml
前提:
  - CGO_ENABLED=1 交叉必须提供目标平台 C 工具链；纯 Go 交叉无此约束
工具链:
  - 原生交叉工具链可靠但笨重；zig cc 一个命令覆盖多目标三元组
可移植:
  - 静态链接换取"拷了就能跑"，代价是体积与许可证约束
CI:
  - 矩阵覆盖 GOOS×GOARCH，产物带平台后缀，避免混淆
```

## Go 版本注意

- CGO_ENABLED=1 时交叉需对应 `CC`/`CXX`；设 `CGO_ENABLED=0` 退化为纯 Go 交叉（丢 cgo 代码，慎用）
- `//go:build` 约束平台相关 cgo 文件，避免非目标平台编译失败
- macOS 交叉需 SDK（osxcross），Windows 需 mingw-w64

## 协同技能

- `go-cgo-development`：CGO 基础、#cgo 指令、类型映射、静态/动态链接方式
- `go-project-layout`：多平台构建产物组织、cmd 分离

## 标准 workflow

```text
1. 列目标矩阵：GOOS×GOARCH(linux/darwin/windows × amd64/arm64)
2. 选工具链：原生交叉 gcc / zig cc(推荐，一命令多目标)
3. 配 CGO_ENABLED=1 + CC/CXX 指向目标工具链
4. pkg-config 交叉：PKG_CONFIG_PATH/sysroot 指向目标平台库
5. (可选)静态链接：-extldflags "-static" / musl，产可移植二进制
6. CI 矩阵：GitHub Actions matrix 或 Docker buildx 多 arch
7. 验证：目标机/QEMU/容器实跑，确认动态库依赖满足
```

## 示例与参考

典型触发语句、推荐输入、输出骨架与常见误区见 [references/examples.md](references/examples.md)。交叉编译命令矩阵、zig cc 目标三元组、静态链接 flags、GitHub Actions matrix yaml、平台坑对照见 [references/patterns.md](references/patterns.md)。

## 设计拆分

具体命令下沉 patterns.md，此处只列决策点：

1. **CGO_ENABLED + CC/CXX** — 交叉必须 `CGO_ENABLED=1` 且 `CC`/`CXX` 指向目标工具链，否则回退纯 Go 丢 cgo 代码。
2. **zig cc 工具链** — `CC="zig cc -target x86_64-linux-musl"`，一个 zig 覆盖多目标三元组，省去装一堆交叉 gcc。
3. **pkg-config 交叉** — `PKG_CONFIG_PATH`/`PKG_CONFIG_SYSROOT_DIR` 指向目标平台 `.pc` 与库，别用主机库。
4. **构建标签** — `//go:build linux && cgo` 隔离平台相关 cgo 文件，非目标平台不编译。
5. **静态链接** — `-ldflags '-extldflags "-static"'` + musl，自包含；注意 glibc 静态坑与许可证。
6. **CI 矩阵** — GitHub Actions `matrix` 或 Docker `buildx` 多 arch；产物命名带 os-arch 后缀。
7. **常见平台坑** — glibc 版本兼容、macOS SDK/osxcross、Windows mingw-w64。

## 检查清单

- [ ] CGO_ENABLED=1 且目标平台 CC/CXX 已配（非 CGO_ENABLED=0 静默丢 cgo）
- [ ] zig cc 或交叉工具链的目标三元组正确
- [ ] pkg-config 指向目标平台库，非主机库
- [ ] 平台相关 cgo 文件有 `//go:build` 约束
- [ ] 静态/动态链接方式明确，目标机依赖可满足
- [ ] CI 矩阵覆盖所需 GOOS×GOARCH，产物带平台标识
- [ ] 目标平台实跑/QEMU 验证通过

## 常见病灶

| 病灶 | 风险 | 修正方式 |
|------|------|----------|
| 交叉时 CGO_ENABLED=0 | 静默丢弃 cgo 代码，功能缺失 | 显式 =1 并配目标 CC |
| 用主机 pkg-config | 链到主机库，目标平台跑不了 | PKG_CONFIG_PATH 指向目标 sysroot |
| 动态链接 + 高版本 glibc | 低版本目标机 GLIBC not found | 静态链接或用 musl/低版本构建机 |
| 忘设 CC 依赖默认 | 交叉回退失败或链到主机工具 | 显式 CC/CXX 指向目标三元组 |
| macOS 无 SDK 交叉 | 找不到系统头/framework | 用 osxcross 提供 SDK |

## 输出模板

```text
【目标矩阵】GOOS×GOARCH 列表
【工具链】原生交叉 / zig cc + 目标三元组
【CGO 配置】CGO_ENABLED=1 + CC/CXX + pkg-config 交叉
【链接方式】静态(musl) / 动态 + 依赖确认
【CI】matrix / buildx 片段 + 产物命名
【验证】目标机 / QEMU / 容器实跑
```
