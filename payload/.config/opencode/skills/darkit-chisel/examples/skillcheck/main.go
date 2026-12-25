// Command skillcheck 仅用于编译期校验 darkit-chisel 技能文档中出现的 API 是否真实存在。
// 它不做断言、不发起真实注入，通过 `go build -tags skillcheck` 即证明技能示例可照抄。
//
//go:build skillcheck

package main

import (
	"bytes"
	"context"

	chisel "cnb.cool/zishuo/chisel"
)

type Config struct {
	Host   string `json:"host"`
	Port   int    `json:"port"`
	Secure bool   `json:"secure"`
}

func main() {
	ctx := context.Background()

	// 密钥生成与 PEM 序列化
	pub, priv, _ := chisel.GenerateEd25519KeyPair()
	privPEM, _ := chisel.MarshalEd25519PrivateKeyPEM(priv)
	pubPEM, _ := chisel.MarshalEd25519PublicKeyPEM(pub)
	priv2, _ := chisel.ParseEd25519PrivateKeyPEM(privPEM)
	pub2, _ := chisel.ParseEd25519PublicKeyPEM(pubPEM)
	obfKey, _ := chisel.GenerateObfuscationKey(32)

	// 客户端：提取
	_, _ = chisel.Extract[Config](ctx,
		chisel.WithVerifier(chisel.NewEd25519Verifier(pub2)),
		chisel.WithDeobfuscator(chisel.NewAESCTRObfuscator(obfKey)),
		chisel.WithDecompressor(chisel.NewGZipCompressor()),
	)
	_, _ = chisel.ExtractFrom[Config](ctx, chisel.Placeholder())
	_, _ = chisel.ExtractFromBytes[Config](ctx, []byte(chisel.Placeholder()))
	_, _ = chisel.ExtractFromReader[Config](ctx, bytes.NewReader(nil), chisel.PlaceholderSize())

	// 生成端：注入
	cfg := Config{Host: "api.example.com", Port: 443, Secure: true}
	_ = chisel.Generate(ctx, "client_template", "client_out", cfg,
		chisel.WithSigner(chisel.NewEd25519Signer(priv2)),
		chisel.WithObfuscator(chisel.NewAESCTRObfuscator(obfKey)),
		chisel.WithCompressor(chisel.NewGZipCompressorWithLimit(1<<20)),
	)
	var out bytes.Buffer
	_ = chisel.GenerateStream(ctx, bytes.NewReader(nil), &out, cfg)

	// 可复用生成器 / 提取器
	gen, _ := chisel.NewGenerator[Config](
		chisel.WithSigner(chisel.NewEd25519Signer(priv2)),
		chisel.WithCompressor(chisel.NewGZipCompressor()),
		chisel.WithMaxSize(16*1024),
	)
	_ = gen.Generate(ctx, "tmpl", "out", cfg)
	_ = gen.GenerateStream(ctx, bytes.NewReader(nil), &out, cfg)

	ext, _ := chisel.NewExtractor[Config](
		chisel.WithVerifier(chisel.NewEd25519Verifier(pub2)),
	)
	_, _ = ext.Extract(ctx)
	_, _ = ext.ExtractFrom(ctx, chisel.Placeholder())
	_, _ = ext.ExtractFromBytes(ctx, []byte(chisel.Placeholder()))
	_, _ = ext.ExtractFromReader(ctx, bytes.NewReader(nil), chisel.PlaceholderSize())

	// Must 变体
	_ = chisel.MustNewGenerator[Config](chisel.WithSigner(chisel.DefaultSigner()))
	_ = chisel.MustNewExtractor[Config](chisel.WithVerifier(chisel.DefaultVerifier()))

	// 默认组件
	_ = chisel.DefaultSigner()
	_ = chisel.DefaultVerifier()
	_ = chisel.DefaultObfuscator()

	// 自定义占位符
	_, _ = chisel.GeneratePlaceholder("MYMARK\x00\x01", 8*1024)

	_ = pubPEM
}
