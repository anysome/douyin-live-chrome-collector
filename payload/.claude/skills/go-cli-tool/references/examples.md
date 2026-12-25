# Go CLI Tool 示例与参考

## 典型触发语句

- “帮吾用 cobra 搭一个多子命令的 Go CLI 工具骨架。”
- “这个命令行工具要支持 viper 配置，flag、环境变量、配置文件优先级怎么排？”
- “给 CLI 加 shell 补全，bash/zsh/fish 都要。”
- “urfave-cli 和 cobra 我该选哪个？工具不大。”
- “CLI 要交互式输入，但在 CI 里跑要能非交互降级。”
- “退出码怎么设计才规范，让脚本能判断成败？”

## 推荐输入信息

开始执行前，最好提供：

- 命令结构：需要哪些子命令、是否有孙命令、各命令职责
- 配置来源：flag / env / 配置文件（yaml/toml/json）及优先级要求
- 分发方式：单二进制、是否 embed 补全脚本/默认配置
- 交互需求：是否需要 prompt、进度条、彩色、表格，是否要兼容 CI/管道
- 补全范围：目标 shell（bash/zsh/fish/powershell）、是否要参数级补全
- 退出码约定：是否有业务自定义码

## 示例输出骨架

```markdown
【框架】
- cobra + viper（多子命令 + 配置分层 + 内置补全）

【命令树】
- mytool
  - serve [dir]      启动服务（本地 flag: --port/-p）
  - version          输出版本
  - completion       生成补全脚本
- 持久 flag: --config / --verbose（挂 root）

【flag/args】
- serve: --port/-p 默认 8080；位置参数 dir 最多 1 个（MaximumNArgs(1)）

【配置】
- viper 优先级: flag(--port) > env(MYTOOL_PORT) > file(~/.mytool.yaml) > 默认(8080)
- 搜索路径: $HOME、当前目录；缺文件降级不报错

【交互补全】
- 非 TTY 检测: 缺参数报错而非阻塞
- completion: bash/zsh/fish/powershell

【退出码】
- 0 成功 / 1 通用错误 / 2 用法错误 / 3 配置错误
- 错误走 stderr，结果走 stdout
```

## 常见误区

- 把所有业务逻辑塞进 `Run`/`RunE`，命令臃肿且无法单测——业务应下沉到独立函数。
- 配置优先级不清：flag、env、文件各读各的，结果不可预期——用 viper 统一收口并明确 flag>env>file。
- 持久 flag 与本地 flag 混用：本该全局的 flag 只挂在某个子命令，或反之。
- 交互式命令在 CI/管道里阻塞挂起——未检测 TTY、缺参数不降级。
- 提供了子命令却没有 shell 补全，用户频繁输错命令名。
- 退出码永远返回 0，或全用 `os.Exit(1)`，脚本无法区分用法错误与业务失败。
- 用 `fmt.Println` 把错误打到 stdout，污染管道输出——错误应走 stderr。
