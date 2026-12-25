# Go CLI Tool 模式细节

SKILL.md 设计拆分的完整代码块下沉于此，需要具体写法时复用。默认以 `cobra` + `viper` 为主，末尾附 `urfave-cli` 对比。

## 框架选型速查

| 框架 | 依赖 | 命令树 | 内置补全 | 适用 |
|------|------|--------|----------|------|
| `spf13/cobra` | 重（+viper） | ✅ 强 | ✅ | 大型 CLI、kubectl/gh 类 |
| `urfave/cli` | 轻 | ✅ | ✅ | 中小工具、API 直观 |
| 标准 `flag` | 零 | ❌ | ❌ | 单命令、极简 |

## cobra 命令树（root + 子命令）

```go
// root.go —— root 只挂子命令，不塞业务逻辑
package cmd

import (
	"fmt"
	"os"

	"github.com/spf13/cobra"
)

// rootCmd 是命令树根节点，仅承载持久 flag 与子命令挂载
var rootCmd = &cobra.Command{
	Use:   "mytool",
	Short: "一个示例 CLI 工具",
	Long:  "mytool 演示 cobra 命令树、持久 flag、viper 配置与 shell 补全。",
	// 无子命令时打印帮助而非报错
	RunE: func(cmd *cobra.Command, args []string) error {
		return cmd.Help()
	},
}

// Execute 是 main 的唯一入口，统一收口错误与退出码
func Execute() {
	if err := rootCmd.Execute(); err != nil {
		// cobra 已把 error 打到 stderr，这里只负责退出码
		os.Exit(1)
	}
}

func init() {
	// 持久 flag 挂 root，所有子命令可见
	rootCmd.PersistentFlags().String("config", "", "配置文件路径 (默认 $HOME/.mytool.yaml)")
	rootCmd.PersistentFlags().Bool("verbose", false, "输出调试日志")
	rootCmd.AddCommand(newServeCmd())
	rootCmd.AddCommand(newVersionCmd())
}
```

```go
// serve.go —— 子命令：本地 flag + args 校验 + 业务下沉
package cmd

import (
	"github.com/spf13/cobra"
	"github.com/spf13/viper"
)

// newServeCmd 构造 serve 子命令，Run 只做装配与调用，业务在 runServe
func newServeCmd() *cobra.Command {
	cmd := &cobra.Command{
		Use:   "serve [dir]",
		Short: "启动服务",
		Args:  cobra.MaximumNArgs(1), // args 校验前置：最多一个位置参数
		RunE: func(cmd *cobra.Command, args []string) error {
			dir := "."
			if len(args) == 1 {
				dir = args[0]
			}
			// 从 viper 读取，已在 PersistentPreRunE 完成绑定
			return runServe(dir, viper.GetInt("port"))
		},
	}
	// 本地 flag：仅作用于 serve
	cmd.Flags().IntP("port", "p", 8080, "监听端口")
	_ = viper.BindPFlag("port", cmd.Flags().Lookup("port"))
	return cmd
}

// runServe 是真正的业务逻辑，独立于 cobra，便于单测
func runServe(dir string, port int) error {
	// ... 启动逻辑
	return nil
}
```

## PersistentPreRunE：配置加载与依赖准备

```go
// rootCmd.PersistentPreRunE 在任意子命令 Run 前执行，统一加载配置、鉴权、初始化依赖
rootCmd.PersistentPreRunE = func(cmd *cobra.Command, args []string) error {
	cfgFile, _ := cmd.Flags().GetString("config")
	return initConfig(cfgFile) // 见下方 viper 优先级
}
```

## viper 配置优先级（flag > env > file > 默认值）

```go
// config.go —— viper 统一收口，四层优先级
package cmd

import (
	"strings"

	"github.com/spf13/viper"
)

// initConfig 建立 flag>env>file>默认 的读取次序
func initConfig(cfgFile string) error {
	// 1) 默认值（最低优先级）
	viper.SetDefault("port", 8080)
	viper.SetDefault("log.level", "info")

	// 2) 配置文件
	if cfgFile != "" {
		viper.SetConfigFile(cfgFile) // 显式指定优先
	} else {
		viper.SetConfigName(".mytool") // 文件名（无扩展名）
		viper.SetConfigType("yaml")
		viper.AddConfigPath("$HOME")
		viper.AddConfigPath(".")
	}
	if err := viper.ReadInConfig(); err != nil {
		// 文件缺失允许降级，其它错误上抛
		if _, ok := err.(viper.ConfigFileNotFoundError); !ok {
			return err
		}
	}

	// 3) 环境变量：MYTOOL_PORT / MYTOOL_LOG_LEVEL（覆盖 file）
	viper.SetEnvPrefix("MYTOOL")
	viper.SetEnvKeyReplacer(strings.NewReplacer(".", "_"))
	viper.AutomaticEnv()

	// 4) flag 优先级最高：已在各子命令用 viper.BindPFlag 绑定
	return nil
}
```

优先级链：`BindPFlag`(flag) > `AutomaticEnv`(env) > `ReadInConfig`(file) > `SetDefault`(默认)。

## 交互 prompt（TTY 检测 + 降级）

```go
import (
	"errors"

	"github.com/AlecAivazis/survey/v2"
	"golang.org/x/term"
	"os"
)

// askName 交互获取名称；非 TTY（管道/CI）直接报错，不阻塞
func askName(fromFlag string) (string, error) {
	if fromFlag != "" {
		return fromFlag, nil // flag 已给值，跳过交互
	}
	if !term.IsTerminal(int(os.Stdin.Fd())) {
		return "", errors.New("非交互环境需通过 --name 传入")
	}
	var name string
	err := survey.AskOne(&survey.Input{Message: "请输入名称:"}, &name)
	return name, err
}
```

## 进度条与彩色输出

```go
import (
	"github.com/fatih/color"
	"github.com/schollz/progressbar/v3"
)

func doWork(total int) {
	bar := progressbar.Default(int64(total))
	for i := 0; i < total; i++ {
		// ... 处理
		_ = bar.Add(1)
	}
	color.Green("✔ 完成") // 彩色输出到 stdout，非 TTY 自动禁用颜色
}
```

## shell 补全（内置 + embed）

```go
// completion.go —— 提供 completion 子命令，输出各 shell 补全脚本
var completionCmd = &cobra.Command{
	Use:                   "completion [bash|zsh|fish|powershell]",
	Short:                 "生成 shell 补全脚本",
	DisableFlagsInUseLine: true,
	ValidArgs:             []string{"bash", "zsh", "fish", "powershell"},
	Args:                  cobra.MatchAll(cobra.ExactArgs(1), cobra.OnlyValidArgs),
	RunE: func(cmd *cobra.Command, args []string) error {
		switch args[0] {
		case "bash":
			return cmd.Root().GenBashCompletionV2(os.Stdout, true)
		case "zsh":
			return cmd.Root().GenZshCompletion(os.Stdout)
		case "fish":
			return cmd.Root().GenFishCompletion(os.Stdout, true)
		case "powershell":
			return cmd.Root().GenPowerShellCompletionWithDesc(os.Stdout)
		}
		return nil
	},
}

// 自定义参数补全：为 serve 的位置参数提供候选
func newServeCmdWithCompletion() *cobra.Command {
	cmd := newServeCmd()
	cmd.ValidArgsFunction = func(cmd *cobra.Command, args []string, toComplete string) ([]string, cobra.ShellCompDirective) {
		return []string{"dev", "prod"}, cobra.ShellCompDirectiveNoFileComp
	}
	return cmd
}
```

安装提示（写进 README）：`mytool completion zsh > "${fpath[1]}/_mytool"`，或 `source <(mytool completion bash)`。

## 语义化退出码

```go
// exitCode 常量，避免散落魔法数
const (
	ExitOK      = 0 // 成功
	ExitError   = 1 // 通用错误
	ExitUsage   = 2 // 用法错误（参数/flag 不合法）
	ExitConfig  = 3 // 配置加载失败（自定义业务码起于 3）
)

// main.go 里根据错误类型映射退出码
func main() {
	if err := cmd.Execute(); err != nil {
		var ue *usageError
		if errors.As(err, &ue) {
			os.Exit(ExitUsage)
		}
		fmt.Fprintln(os.Stderr, "error:", err) // 错误走 stderr
		os.Exit(ExitError)
	}
}
```

## urfave-cli 对比（v2，轻量场景）

```go
// urfave/cli 无需 init 注册，命令树用嵌套 struct 声明，更紧凑
package main

import (
	"fmt"
	"os"

	"github.com/urfave/cli/v2"
)

func main() {
	app := &cli.App{
		Name:  "mytool",
		Usage: "示例 CLI",
		Flags: []cli.Flag{ // 全局 flag，等价 cobra 持久 flag
			&cli.IntFlag{Name: "port", Aliases: []string{"p"}, Value: 8080, EnvVars: []string{"MYTOOL_PORT"}},
		},
		Commands: []*cli.Command{
			{
				Name:  "serve",
				Usage: "启动服务",
				Action: func(c *cli.Context) error { // Action 等价 cobra RunE
					fmt.Println("serve on", c.Int("port"))
					return nil
				},
			},
		},
	}
	// app.Run 返回 error，退出码由调用方决定
	if err := app.Run(os.Args); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
```

对比要点：cobra 命令树用 `AddCommand` 显式装配、补全与生成器更全；urfave-cli 用嵌套 struct 声明、`EnvVars` 直接绑定环境变量、样板更少。多层子命令与 shell 补全需求强时选 cobra，中小工具选 urfave-cli。
