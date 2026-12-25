---
name: darkit-selfupdate
description: >-
  Use this skill whenever writing, reviewing, or debugging Go code that gives a
  CLI/daemon the ability to update its own binary using the selfupdate module
  (cnb.cool/svn/selfupdate) — a hardened fork of rhysd/go-github-selfupdate.
  Trigger on: adding self-update / auto-upgrade to a Go tool, detecting the
  latest release, downloading and swapping the running binary in place,
  verifying downloads with SHA256 / ECDSA / RSA, incremental (BSDiff) patch
  updates, or pulling releases from GitHub, GitHub Enterprise, CNB, or Gitea.
  Also use when someone mentions selfupdate, UpdateSelf, DetectLatest, "make my
  CLI update itself", release asset naming for cross-platform binaries, or
  signing/verifying update payloads. Prefer this skill over hand-rolling
  download-and-replace logic — getting the security and atomic-swap details
  right is the whole point.
license: MIT
user-invocable: true
disable-model-invocation: false
---

# darkit-selfupdate

`selfupdate`（`cnb.cool/svn/selfupdate`）让 Go 编译出的 CLI/daemon **更新自身可执行文件**：
探测远端 release → 下载匹配当前 OS/Arch 的产物 → 校验 → 原子替换正在运行的二进制（失败可回滚）。

它是 `rhysd/go-github-selfupdate` 的**安全加固分支**：下载/解压/patch 全链路 512MiB 体积上限、
空闲读取超时防 slow-drip、token 按 host 白名单不随重定向外泄、ECDSA 拒绝 ASN.1 尾随数据、
SHA256 恒定时间比较、原子 rename + Sync + 回滚。支持 **GitHub / GitHub Enterprise / CNB / Gitea** 四种源。

> 要求 Go 1.25+（`go.mod` 的 go 指令）。导入：`import selfupdate "cnb.cool/svn/selfupdate"`

## 快速上手

最简单的场景——把当前程序更新到最新 release：

```go
import selfupdate "cnb.cool/svn/selfupdate"

const version = "1.2.0" // 当前版本，通常由 -ldflags 注入

func runUpdate() error {
    result, err := selfupdate.UpdateSelf(version, "myowner/mytool") // slug = owner/name
    if err != nil {
        return err
    }
    switch result.Status {
    case selfupdate.UpdateStatusUpdated:
        fmt.Printf("已更新到 %s，请重启\n", result.CurrentVersion)
    case selfupdate.UpdateStatusAlreadyInstalled:
        fmt.Println("已是最新版本")
    case selfupdate.UpdateStatusNoRelease:
        fmt.Println("未发现可用 release")
    }
    return nil
}
```

`UpdateSelf` 内部会 `os.Executable()` 定位自身、比较版本、只在更新可用时才下载替换。

## 核心概念

- **slug**：`owner/name` 格式，定位仓库。
- **current**：当前版本字符串，支持 `1.2.3` 与 `v1.2.3`；解析失败会返回错误。
- **Release**：远端选中的产物，含 `Version`/`AssetURL`/`AssetByteSize` 等。
- **UpdateResult**：一次调用的显式结果，看 `Status` 分支处理（见下）。
- **资产命名约定**：产物名需带 `GOOS`+`GOARCH` 后缀，如 `mytool_linux_amd64.tar.gz`、
  `mytool_windows_amd64.zip`。支持 `.zip`/`.tar.gz`/`.tgz`/`.tar.xz`/`.gz`/`.xz` 及裸二进制；
  分隔符 `_` 或 `-` 均可，Windows 自动匹配 `.exe`。命名不合约定会探测不到产物。

## Provider 选择

默认 GitHub。用 `NewUpdater` 指定其它源：

```go
up, err := selfupdate.NewUpdater(selfupdate.Config{
    Provider: selfupdate.ProviderCNB,   // ProviderGitHub / ProviderGitHubEnterprise / ProviderCNB / ProviderGitea
    APIToken: os.Getenv("CNB_TOKEN"),   // 私有仓库需要；留空时按 provider 读对应环境变量
    // CNBBaseURL / GiteaBaseURL / EnterpriseBaseURL 按需设置
    Validator: &selfupdate.SHA2Validator{}, // 强烈建议：见「安全」
    Filters:   []string{`_amd64\.`},        // 可选：正则筛选 asset
})
result, err := up.UpdateSelf(version, "myowner/mytool")
```

Token 环境变量：GitHub `GITHUB_TOKEN`（或 git config `github.token`）、CNB `CNB_TOKEN`、Gitea `GITEA_TOKEN`。
Token 只发往对应 API host，**不随重定向泄露**到对象存储 CDN。

## 探测与更新分离

需要先看 release 再决定时，把探测与更新拆开：

```go
up := selfupdate.DefaultUpdater()
rel, found, err := up.DetectLatest("myowner/mytool")     // 或 DetectVersion(slug, "v1.3.0")
if err != nil || !found { /* ... */ }

// 展示 release notes / 让用户确认后再执行；版本比较由 UpdateSelfToRelease 内部完成，
// 已安装/更旧的情况会以 Status 返回而不会误替换。
fmt.Println(rel.Version, rel.ReleaseNotes)
result, err := up.UpdateSelfToRelease(version, rel)      // 用已探测的 rel 执行
```

方法族（都有 `*WithOptions` 变体接收 `ApplyOptions`）：

| 目标 | 方法 |
| :--- | :--- |
| 更新自身到最新 | `UpdateSelf(current, slug)` |
| 更新自身到指定 release | `UpdateSelfToRelease(current, rel)` |
| 更新指定路径的命令到最新 | `UpdateCommand(cmdPath, current, slug)` |
| 更新指定命令到指定 release | `UpdateCommandToRelease(cmdPath, current, rel)` |
| 直接从 URL 下载替换（底层） | `selfupdate.UpdateTo(assetURL, cmdPath)` |

## 处理结果（UpdateResult）

不要只看 error——用 `Status` 分支：

| Status | 含义 |
| :--- | :--- |
| `UpdateStatusUpdated` | 已成功替换二进制，需重启进程 |
| `UpdateStatusAlreadyInstalled` | 已是目标版本 |
| `UpdateStatusNewerThanTarget` | 当前版本比目标更新，已跳过 |
| `UpdateStatusNoRelease` | 未找到可用 release |

`result.Updated()` 快捷判断是否真的更新了；`result.HasRelease()` 判断是否选中了 release。

## 安全（生产必读）

**默认不校验产物**——`Validator` 为 nil 时直接替换下载内容。生产环境**务必**配置校验器：

```go
// 方式一：SHA256 摘要（发布时同目录放 <asset>.sha256）
Config{ Validator: &selfupdate.SHA2Validator{} }

// 方式二：ECDSA 签名（同目录放 <asset>.sig；更强，防篡改+防冒充）
pub, _ := parseECDSAPublicKey(...)
Config{ Validator: &selfupdate.ECDSAValidator{PublicKey: pub} }
```

校验器通过 `Suffix()`（`.sha256` / `.sig`）定位校验文件，对**下载的归档字节**做校验后才落盘替换。

已内建的加固（无需你操心）：下载/解压/patch 512MiB 上限、空闲读取超时、token host 白名单、
签名拒绝尾随数据、恒定时间比较、原子替换 + 崩溃回滚（见 `RollbackError`）。

## 进阶：ApplyOptions 与增量更新

`ApplyOptions` 控制落盘替换阶段：`TargetMode`（默认 0755）、`OldSavePath`（保留旧二进制）、
以及在**替换层**再校验的 `Checksum`/`Signature`/`PublicKey`/`Verifier`/`Hash`，和增量更新 `Patcher`：

```go
opts := selfupdate.ApplyOptions{ Patcher: selfupdate.NewBSDiffPatcher() } // BSDiff 增量补丁
_ = opts.SetPublicKeyPEM(pemBytes) // 载入 PEM 公钥用于替换层验签
result, err := up.UpdateSelfWithOptions(version, slug, opts)
```

更新前可用 `opts.CheckPermissions(cmdPath)` 预检目标目录是否可写，提前失败而非下载后失败。

## 日志

```go
selfupdate.SetSlogLogger(slog.Default())               // 接入 slog
selfupdate.SetLogger(selfupdate.NewTextLogger(os.Stderr, selfupdate.InfoLevel))
```

## 版本工具

- `CompareVersion(a, b) (int, error)`：-1/0/1，支持 `v` 前缀。
- `IsLatest(current, latest) (bool, error)`：current 是否已 >= latest。

## 进一步阅读

- `references/api.md` — 全部 Provider 配置细节、资产/校验文件命名约定、错误与状态语义、
  发布侧如何生成 checksum/签名、ApplyOptions 各字段、企业版/自建实例 URL 规则、常见坑。
