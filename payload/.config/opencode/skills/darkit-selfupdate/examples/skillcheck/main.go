// Command skillcheck 仅用于编译期校验 darkit-selfupdate 技能文档中出现的 API 是否真实存在。
// 它不做断言、不发起网络请求，通过 `go build` 即证明技能示例可照抄。
//
//go:build skillcheck

package main

import (
	"crypto/ecdsa"
	"fmt"
	"log/slog"
	"os"

	selfupdate "cnb.cool/svn/selfupdate"
)

const version = "1.2.0"

func main() {
	// 快捷入口
	result, err := selfupdate.UpdateSelf(version, "myowner/mytool")
	if err != nil {
		panic(err)
	}
	switch result.Status {
	case selfupdate.UpdateStatusUpdated:
		fmt.Println("updated to", result.CurrentVersion)
	case selfupdate.UpdateStatusAlreadyInstalled:
	case selfupdate.UpdateStatusNewerThanTarget:
	case selfupdate.UpdateStatusNoRelease:
	}
	_ = result.Updated()
	_ = result.HasRelease()

	// 各 Provider 配置
	for _, cfg := range []selfupdate.Config{
		{Provider: selfupdate.ProviderGitHub, APIToken: os.Getenv("GITHUB_TOKEN")},
		{Provider: selfupdate.ProviderGitHubEnterprise, EnterpriseBaseURL: "https://ghe.example.com/api/v3/"},
		{Provider: selfupdate.ProviderCNB, APIToken: os.Getenv("CNB_TOKEN"), CNBBaseURL: "https://api.cnb.cool/"},
		{Provider: selfupdate.ProviderGitea, APIToken: os.Getenv("GITEA_TOKEN"), GiteaBaseURL: "https://gitea.com"},
	} {
		cfg.Validator = &selfupdate.SHA2Validator{}
		cfg.Filters = []string{`_amd64\.`}
		up, err := selfupdate.NewUpdater(cfg)
		if err != nil {
			continue
		}
		_ = up
	}

	up := selfupdate.DefaultUpdater()

	// 探测
	rel, found, err := up.DetectLatest("myowner/mytool")
	_, _, _ = rel, found, err
	rel, found, err = up.DetectVersion("myowner/mytool", "v1.3.0")
	if found && err == nil {
		fmt.Println(rel.Version, rel.AssetURL, rel.AssetByteSize, rel.ReleaseNotes)
		_, _ = up.UpdateSelfToRelease(version, rel)
		_, _ = up.UpdateCommandToRelease("/usr/local/bin/mytool", version, rel)
	}

	// 各更新入口
	_, _ = up.UpdateCommand("/usr/local/bin/mytool", version, "myowner/mytool")
	_ = up.UpdateTo(rel, "/usr/local/bin/mytool")
	_ = selfupdate.UpdateTo("https://example.com/mytool_linux_amd64.tar.gz", "/usr/local/bin/mytool")

	// ApplyOptions + 增量更新 + 替换层验签
	opts := selfupdate.ApplyOptions{
		Patcher:  selfupdate.NewBSDiffPatcher(),
		Verifier: selfupdate.NewECDSASignatureVerifier(),
		Hash:     0,
	}
	_ = opts.SetPublicKeyPEM([]byte("-----BEGIN PUBLIC KEY-----\n...\n-----END PUBLIC KEY-----"))
	_ = opts.CheckPermissions("/usr/local/bin/mytool")
	_, _ = up.UpdateSelfWithOptions(version, "myowner/mytool", opts)
	_ = selfupdate.NewRSASignatureVerifier()

	// ECDSA 校验器
	var pub *ecdsa.PublicKey
	_ = &selfupdate.ECDSAValidator{PublicKey: pub}

	// 版本工具
	_, _ = selfupdate.CompareVersion("1.2.0", "v1.3.0")
	_, _ = selfupdate.IsLatest("1.3.0", "1.2.0")

	// 日志
	selfupdate.SetSlogLogger(slog.Default())
	selfupdate.SetLogger(selfupdate.NewTextLogger(os.Stderr, selfupdate.InfoLevel))

	// 回滚错误
	_ = selfupdate.RollbackError(err)
}
