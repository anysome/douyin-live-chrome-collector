---
name: go-cli-tool
description: Go CLI 工具开发模板。覆盖 cobra/urfave-cli 框架、命令树、子命令、flag/参数、viper 配置、交互式、shell 补全。当用户提到 Go CLI、cobra、urfave、命令行工具、子命令、flag、viper 配置、shell 补全时路由到此。
license: MIT
user-invocable: false
disable-model-invocation: false
---

# 符箓模板 · Go CLI Tool

## 适用场景

| 场景 | 触发词 | 目标 |
|------|--------|------|
| 命令行工具 | Go CLI、命令行工具、flag | 快速搭起可分发的 CLI 骨架 |
| 多子命令 CLI | cobra、urfave、子命令、命令树 | 分层命令树、持久 flag、args 校验 |
| 配置分层 | viper、配置优先级、env、config file | 明确 flag>env>file 的读取次序 |
| 开发者工具 | 交互式、shell 补全、进度条 | 交互体验、补全脚本、语义化退出码 |

## 核心原则

```yaml
命令树:
  - root 只挂子命令不塞业务，业务下沉，Run/RunE 只装配调用
  - args 校验前置（cobra.ExactArgs 等），PreRun 做依赖准备
配置:
  - 优先级明确 flag > env > config file > 默认值
  - viper.BindPFlag 绑定 flag，AutomaticEnv 接管环境变量
可靠性:
  - 退出码语义化：0 成功 / 1 通用错误 / 2 用法错误 / >2 业务码
  - 错误走 RunE 返回，root 统一输出 stderr，禁止散落 os.Exit
```

## Go 版本注意

- 1.16+ `//go:embed` 内嵌模板、补全脚本、默认配置，免运行时依赖外部文件；补全脚本可 embed 后随 `completion` 子命令输出，代码见 patterns.md。

## 协同技能

- `darkit-zcli`：darkit 特定 CLI 框架（本技能讲通用 cobra/urfave）；`darkit-sysconf`：darkit 配置加载与热更新
- `go-project-layout`：`cmd/` 组织、命令文件拆分与放置

## 标准 workflow

```text
1. 选框架：功能全用 cobra / 轻量用 urfave-cli / 极简用标准 flag
2. 设计命令树：root → 子命令 → 孙命令，划清持久 flag 归属
3. 定义 flag/args：命名、缩写、默认值、必填与校验
4. 配置分层：viper 绑定 flag + env + 文件，确定优先级
5. 补交互与补全：prompt、进度条、彩色输出、shell 补全
6. 收口退出码与错误输出：stderr 走错误，退出码语义化
```

## 示例与参考

触发语句、推荐输入、输出骨架与常见误区见 [references/examples.md](references/examples.md)。cobra 命令树、持久 flag、viper 优先级、交互 prompt、shell 补全与 urfave-cli 对比代码见 [references/patterns.md](references/patterns.md)。

## 设计拆分

### 1. 框架选型

- `cobra`：功能最全（命令树、补全、生成器），大型 CLI 首选，配合 viper；`urfave-cli`：轻量、API 直观，中小工具够用；标准 `flag`：极简、零依赖，无子命令时最省。

### 2. 命令树

- root 只挂子命令，`RunE` 优先 `Run`（可返回错误）；持久 flag（`PersistentFlags`）挂父命令，本地 flag（`Flags`）只作用当前命令。
- args 校验用内置 validator（`ExactArgs`/`MinimumNArgs`/`OnlyValidArgs`）；`PersistentPreRunE` 做配置加载、鉴权、依赖初始化，代码见 patterns.md。

### 3. 配置分层

- 优先级 flag > env > config file > 默认值，viper 收口：`BindPFlag` 绑定 flag、`AutomaticEnv` + `SetEnvPrefix` 接管环境变量；搜索路径与格式（yaml/toml/json）显式声明，缺失要降级。

### 4. 交互

- prompt（`survey`/`promptui`）、进度条（`progressbar`）、彩色（`fatih/color`）、表格（`tablewriter`）；非 TTY（管道/CI）降级为非交互：检测 `isatty`，缺参数直接报错而非阻塞。

### 5. shell 补全

- cobra 内置 `completion bash|zsh|fish|powershell`，自定义补全用 `ValidArgsFunction`；脚本可随二进制 embed，文档给出 source 方式。

### 6. 退出码与错误输出

- 退出码：`0` 成功、`1` 通用错误、`2` 用法错误、`>2` 自定义业务码；错误走 stderr、结果走 stdout，便于管道消费。

## 检查清单

- [ ] 框架选型与命令树分层已确定，持久/本地 flag 归属清晰、args 有校验
- [ ] 配置优先级 flag>env>file 已用 viper 落实
- [ ] 交互在非 TTY 下有非交互降级，shell 补全已生成并给出安装方式
- [ ] 退出码语义化，错误走 stderr

## 常见病灶

| 病灶 | 风险 | 修正方式 |
|------|------|----------|
| 所有逻辑塞进 Run | 难测、命令臃肿 | 业务下沉，Run 只装配调用 |
| flag 优先级混乱 | 配置来源不可预期 | viper 统一收口，明确 flag>env>file |
| 无 shell 补全 | 用户体验差、易输错 | 生成 completion 并写安装文档 |
| 退出码不规范 | 脚本无法判断成败 | 语义化退出码 + 错误走 stderr |

## 输出模板

```text
【框架】cobra / urfave-cli / 标准 flag + 选型理由
【命令树】root → 子命令 → 孙命令 + 持久 flag 归属
【flag/args】命名 / 默认值 / 必填 / 校验
【配置】viper 优先级 flag>env>file + 搜索路径
【交互补全】prompt / 进度条 / completion + 非 TTY 降级
【退出码】0/1/2/>2 语义 + stderr 错误输出
```
