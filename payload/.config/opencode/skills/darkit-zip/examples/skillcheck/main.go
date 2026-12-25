// Command skillcheck 仅用于编译期校验 darkit-zip 技能文档中出现的 API 是否真实存在。
// 它不做断言、不落盘，通过 `go build -tags skillcheck` 即证明技能示例可照抄。
//
//go:build skillcheck

package main

import (
	"errors"
	"io"
	"os"

	zip "cnb.cool/svn/zip"
)

func main() {
	// 写入
	var out io.Writer = os.Stdout
	w := zip.NewWriter(out)
	fw, _ := w.Create("a.txt")
	_, _ = io.WriteString(fw, "hello")
	fw, _ = w.CreateHeader(&zip.FileHeader{Name: "big.bin", Method: zip.Zstandard})
	fw, _ = w.CreateHeader(&zip.FileHeader{Name: "x.lzma", Method: zip.LZMA})
	fw, _ = w.CreateHeader(&zip.FileHeader{Name: "s.bin", Method: zip.Store})
	_ = w.SetDeflateLevel(6)
	_ = w.SetComment("archive")
	_ = w.AddFS(os.DirFS("."))

	// 加密写入
	ew, _ := w.Encrypt("secret.txt", "password", zip.AES256Encryption)
	_, _ = io.WriteString(ew, "top secret")

	fh := &zip.FileHeader{Name: "doc.pdf", Method: zip.Deflate}
	fh.SetPassword("password")
	fh.SetEncryptionMethod(zip.AES128Encryption)
	fh.PBKDF2Iterations = zip.DefaultPBKDF2Iterations
	_ = fh.IsEncrypted()
	_ = fh.Mode()
	_ = fh.FileInfo()
	_, _ = w.CreateHeader(fh)
	_ = w.Flush()
	_ = w.Close()

	// PBKDF2 常量
	_ = zip.MinPBKDF2Iterations
	_ = zip.LegacyPBKDF2Iterations

	// 加密方法常量
	for _, m := range []zip.EncryptionMethod{
		zip.StandardEncryption, zip.AES128Encryption, zip.AES192Encryption, zip.AES256Encryption,
	} {
		_ = m
	}

	// 读取
	rc, err := zip.OpenReader("in.zip")
	if err == nil {
		defer rc.Close()
		for _, f := range rc.File {
			if f.IsEncrypted() {
				f.SetPassword("password")
			}
			r, e := f.Open()
			if e == nil {
				_, _ = io.Copy(io.Discard, r)
				_ = r.Close()
			}
			_, _ = f.OpenRaw()
		}
		_, _ = rc.Open("a.txt") // fs.FS
	}

	// NewReader
	if raf, e := os.Open("in.zip"); e == nil {
		if st, e2 := raf.Stat(); e2 == nil {
			_, _ = zip.NewReader(raf, st.Size())
		}
		_ = raf.Close()
	}

	// 安全解压
	opts := &zip.ExtractOptions{
		Password:      "password",
		MaxTotalBytes: 500 << 20,
		MaxFiles:      10000,
		Overwrite:     false,
		DirPerm:       0o755,
	}
	_, _ = zip.Extract("in.zip", "/tmp/dest", opts)
	if rc != nil {
		_, _ = rc.ExtractTo("/tmp/dest", opts)
	}

	// 错误类型
	_ = errors.Is(err, zip.ErrInsecurePath)
	_ = zip.ErrExtractTooLarge
	_ = zip.ErrPassword
	_ = zip.ErrWeakPBKDF2

	// ZipCrypto 直用 helper（仅兼容场景）
	_ = zip.NewZipCrypto
	_ = zip.ZipCryptoEncryptor
	_ = zip.ZipCryptoDecryptor

	// 自定义压缩注册
	zip.RegisterCompressor(200, nil)
	zip.RegisterDecompressor(200, nil)
}
