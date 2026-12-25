# selfupdate API 参考

> 与 SKILL.md 配套的详尽参考，按需查阅。

## 目录

1. [Provider 配置](#provider-配置)
2. [资产与校验文件命名约定](#资产与校验文件命名约定)
3. [发布侧：生成 checksum 与签名](#发布侧生成-checksum-与签名)
4. [Updater 方法族](#updater-方法族)
5. [ApplyOptions 字段](#applyoptions-字段)
6. [UpdateResult 与状态语义](#updateresult-与状态语义)
7. [校验器 Validator](#校验器-validator)
8. [版本解析规则](#版本解析规则)
9. [内建安全加固](#内建安全加固)
10. [常见坑](#常见坑)

## Provider 配置

`Config.Provider` 取值与默认：

| Provider | 常量 | 默认 Base URL | Token 环境变量 |
| :--- | :--- | :--- | :--- |
| GitHub | `ProviderGitHub`（默认） | api.github.com | `GITHUB_TOKEN`，否则 git config `github.token` |
| GitHub Enterprise | `ProviderGitHubEnterprise` | `EnterpriseBaseURL`（必填） | `GITHUB_TOKEN` |
| CNB | `ProviderCNB` | `https://api.cnb.cool/`（可用 `CNBBaseURL` 覆盖） | `CNB_TOKEN` |
| Gitea | `ProviderGitea` | `https://gitea.com`（可用 `GiteaBaseURL` 覆盖） | `GITEA_TOKEN` |

- **企业版 URL**：`EnterpriseBaseURL` 一般形如 `https://ghe.example.com/api/v3/`；
  `EnterpriseUploadURL` 留空则复用 base。库只做下载，UploadURL 不参与功能。
- **Gitea Base URL**：可传实例根（自动补 `/api/v1/`）或已带 `/api/v1` 的地址。
- **CNB Base URL**：需带 scheme 与 host，末尾自动补 `/`。
- **Token 只发往对应 API host**：由 host 白名单控制，重定向到对象存储/CDN 时**不会**带上 token。
- `Filters []string`：正则列表，任一匹配 asset 名即入选，用于在多产物中筛选。

## 资产与校验文件命名约定

探测时按 `GOOS`、`GOARCH` 组合后缀匹配 release asset 名。对每个 `GOOS_GOARCH`（分隔符
`_` 或 `-`）尝试扩展名：`.zip` `.tar.gz` `.tgz` `.gzip` `.gz` `.tar.xz` `.xz` 和空（裸二进制）。
Windows 额外匹配带 `.exe` 的形态。

示例（可被正确识别）：

```
mytool_linux_amd64.tar.gz
mytool-darwin-arm64.zip
mytool_windows_amd64.exe.zip
mytool_linux_arm64          (裸二进制)
```

归档内部的可执行文件名需等于命令名（如 `mytool`）或全限定名（`mytool_linux_amd64`）。

**校验文件命名** = `<asset 名> + Validator.Suffix()`：

```
mytool_linux_amd64.tar.gz.sha256   (SHA2Validator)
mytool_linux_amd64.tar.gz.sig      (ECDSAValidator)
```

每个 asset 配一个独立校验文件（`.sha256` 内容取第一个空白分隔字段作为 hash，兼容
`sha256sum` 输出）。校验针对**下载的归档字节**，而非解压后的二进制。

## 发布侧：生成 checksum 与签名

```bash
# SHA256（每个 asset 一个）
sha256sum mytool_linux_amd64.tar.gz > mytool_linux_amd64.tar.gz.sha256

# ECDSA 签名（对归档做 SHA256 后签名，ASN.1 DER 编码的 r,s）
openssl dgst -sha256 -sign ec_private.pem \
  -out mytool_linux_amd64.tar.gz.sig mytool_linux_amd64.tar.gz
```

客户端用对应 ECDSA 公钥构造 `ECDSAValidator{PublicKey: pub}`。

## Updater 方法族

创建：`NewUpdater(Config) (*Updater, error)`；快捷：`DefaultUpdater()`（GitHub 默认配置）。

探测（只选远端 release，不比较本地版本）：
- `DetectLatest(slug) (*Release, bool, error)`
- `DetectVersion(slug, version) (*Release, bool, error)`

更新（比较本地版本，按需下载替换；每个都有 `*WithOptions` 变体接 `ApplyOptions`）：
- `UpdateSelf(current, slug)` / `UpdateSelfToRelease(current, rel)`
- `UpdateCommand(cmdPath, current, slug)` / `UpdateCommandToRelease(cmdPath, current, rel)`
- `UpdateTo(rel, cmdPath)`：对已知 rel 下载替换（走 provider 下载，可跟随重定向）

包级快捷函数同名可用（内部用 `DefaultUpdater()`），另有底层
`selfupdate.UpdateTo(assetURL, cmdPath)` 直接按 URL 下载替换（不校验私有 release）。

## ApplyOptions 字段

| 字段 | 说明 |
| :--- | :--- |
| `TargetMode os.FileMode` | 新文件权限，默认 `0755` |
| `OldSavePath string` | 旧二进制保留路径；留空则更新成功后删除 |
| `Checksum []byte` | 替换层再校验的摘要；为空不校验 |
| `PublicKey crypto.PublicKey` / `Signature []byte` | 替换层验签；二者需同时提供 |
| `Verifier SignatureVerifier` | 验签算法，默认 ECDSA |
| `Hash crypto.Hash` | 摘要算法，默认 SHA256 |
| `Patcher BinaryPatcher` | 增量补丁算法（`NewBSDiffPatcher()`）；为空则整包替换 |

辅助：`(*ApplyOptions).SetPublicKeyPEM(pem)` 载入 PEM 公钥；
`ApplyOptions.CheckPermissions(cmdPath)` 预检目标目录可写性。

注意区分两层校验：`Config.Validator` 校验**下载的归档**（探测阶段用 `Suffix` 找校验文件）；
`ApplyOptions` 的 Checksum/Signature 是**替换落盘阶段**对最终二进制的再校验，二者可叠加。

## UpdateResult 与状态语义

```go
type UpdateResult struct {
    Status          UpdateStatus
    PreviousVersion string
    CurrentVersion  string
    Release         *Release
}
```

| Status | 含义 | 后续动作 |
| :--- | :--- | :--- |
| `UpdateStatusUpdated` | 已替换二进制 | 提示用户重启进程 |
| `UpdateStatusAlreadyInstalled` | 已是目标版本 | 无需动作 |
| `UpdateStatusNewerThanTarget` | 本地比目标更新 | 跳过（防降级） |
| `UpdateStatusNoRelease` | 未找到 release | 无可更新 |

`result.Updated()` → 是否真的替换了；`result.HasRelease()` → 是否选中 release。

## 校验器 Validator

```go
type Validator interface {
    Validate(release, asset []byte) error
    Suffix() string
}
```

内建：
- `&SHA2Validator{}` — `.sha256`，恒定时间比较 hex 摘要。
- `&ECDSAValidator{PublicKey: pub}` — `.sig`，ASN.1 DER 签名，**拒绝尾随数据**、校验 r/s 非空。

替换层验签器（用于 `ApplyOptions.Verifier`）：`NewECDSASignatureVerifier()`、
`NewRSASignatureVerifier()`。增量补丁：`NewBSDiffPatcher()`。

## 版本解析规则

- 支持 `1.2.3` 与 `v1.2.3`；空字符串或非法语义化版本返回错误。
- `CompareVersion(a, b) (int, error)` → -1/0/1。
- `IsLatest(current, latest) (bool, error)` → current 是否 >= latest。
- 更新方法内部用版本比较决定 `Updated`/`AlreadyInstalled`/`NewerThanTarget`，无需手动比。

## 内建安全加固

无需调用方操心，但 review 时应知道这些不变量：

- 下载、解压（zip/tar/gz/xz）、BSDiff patch 全链路 **512MiB 体积上限**，防 zip/patch 炸弹。
- 下载响应体 **空闲读取超时**（默认 60s 无数据即断），防 slow-drip 长期占用。
- Token 按 **host 白名单** 注入，重定向到异 host **不带 token**。
- ECDSA 签名 **拒绝 ASN.1 尾随数据**；SHA256 **恒定时间比较**。
- 替换用 **临时文件 + Sync + 原子 rename**，失败尽力回滚（`RollbackError(err)` 取回滚错误）。
- 依赖已升级 go-github v78，**不再引入 openpgp**。

## 常见坑

- **忘了配 Validator**：默认不校验，等于信任任意下载内容。生产必配 SHA2 或 ECDSA。
- **资产命名不含 GOOS_GOARCH**：探测不到产物，`DetectLatest` 返回 `found=false`。
- **校验文件名不匹配**：必须是 `<asset>.sha256` / `<asset>.sig`，否则探测报“找不到校验文件”。
- **只看 error 不看 Status**：`err==nil` 但 `Status` 可能是 AlreadyInstalled/NoRelease，别当成“已更新”。
- **Windows 就地替换正在运行的 exe**：本库用原子 rename 处理；但更新后需重启进程才生效。
- **私有仓库**：需要正确的 Token 与 host；`selfupdate.UpdateTo(url,...)` 这种裸 URL 方式不适用私有 release。
