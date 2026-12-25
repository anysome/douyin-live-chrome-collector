// Command skillcheck 仅用于编译期校验 darkit-onnxruntime 技能文档中出现的 API 是否真实存在。
// 它不做断言、不加载运行库，通过 `CGO_ENABLED=1 go build -tags skillcheck` 即证明技能示例可照抄。
//
//go:build skillcheck

package main

import (
	"fmt"
	"time"

	ort "cnb.cool/svn/onnxruntime"
)

// stubAuth 是 ort.Authorization 的最小实现，仅供编译校验。
type stubAuth struct{}

func (stubAuth) Validate(string) error       { return nil }
func (stubAuth) HasModule(string) bool       { return true }
func (stubAuth) GetModuleQuota(string) int   { return 0 }
func (stubAuth) ValidateModule(string) error { return nil }
func (stubAuth) ExpiresAt() time.Time        { return time.Time{} }
func (stubAuth) MachineIDs() []string        { return []string{"machine-1"} }

func main() {
	// 环境
	ort.SetSharedLibraryPath("/path/to/libonnxruntime.so")
	_ = ort.IsInitialized()
	_ = ort.GetVersion()
	if err := ort.InitializeEnvironment(); err != nil {
		return
	}
	defer ort.DestroyEnvironment()

	// 张量
	input, _ := ort.NewTensor(ort.NewShape(1, 3), []float32{1, 2, 3})
	defer input.Destroy()
	_ = input.GetData()
	_ = input.GetShape()
	input.ZeroContents()
	clone, _ := input.Clone()
	_ = clone.Destroy()
	output, _ := ort.NewEmptyTensor[float32](ort.NewShape(1, 2))
	defer output.Destroy()

	// 选项与执行后端
	opts, _ := ort.NewSessionOptions()
	defer opts.Destroy()
	_ = opts.AppendExecutionProviderCoreML(0)
	_ = opts.AppendExecutionProviderDirectML(0)

	// 定长会话
	as, err := ort.NewAdvancedSession("model.onnx",
		[]string{"input"}, []string{"output"},
		[]ort.Value{input}, []ort.Value{output}, opts)
	if err == nil {
		_ = as.Run()
		_ = as.Destroy()
	}

	// 动态会话
	ds, err := ort.NewDynamicAdvancedSession("model.onnx",
		[]string{"input"}, []string{"output"}, nil)
	if err == nil {
		outs := []ort.Value{nil}
		_ = ds.Run([]ort.Value{input}, outs)
		_ = ds.Destroy()
	}

	// 模型信息
	ins, outsInfo, _ := ort.GetInputOutputInfo("model.onnx")
	for _, in := range ins {
		fmt.Println(in.Name, in.Dimensions, in.DataType, in.OrtValueType)
	}
	_ = outsInfo

	// 加密模型
	key, _ := ort.GenerateEncryptionKey()
	salt, _ := ort.GenerateEncryptionKey()
	pwKey, _ := ort.DeriveKeyFromPassword("passphrase", salt, 0)
	_ = ort.EncryptModel("model.onnx", "model.enc", key)
	_ = ort.DecryptModel("model.enc", "model.dec.onnx", key)
	enc, _ := ort.EncryptModelData([]byte("model"), pwKey)
	_, _ = ort.DecryptModelData(enc, pwKey)
	_, _ = ort.NewDynamicAdvancedSessionFromEncryptedFile("model.enc", key,
		[]string{"input"}, []string{"output"}, nil)
	_, _ = ort.NewAdvancedSessionFromEncryptedData(enc, key,
		[]string{"input"}, []string{"output"}, []ort.Value{input}, []ort.Value{output}, nil)
	_, _, _ = ort.GetInputOutputInfoFromEncryptedFile("model.enc", key)

	// 授权模型
	cfg := ort.AuthorizedModelConfig{
		ModuleName:         "face-detect",
		MachineID:          "machine-1",
		Authorization:      stubAuth{},
		ValidateOnEveryRun: true,
		QuotaTracker:       ort.NewInMemoryQuotaTracker(),
	}
	_ = ort.DeriveModelKey("machine-1", "face-detect", salt)
	mk, _ := ort.DeriveModelKeyFromAuth(stubAuth{}, "face-detect", salt)
	_ = mk
	_ = ort.EncryptModelForMachine("model.onnx", "m.enc", "machine-1", "face-detect", salt)
	asess, err := ort.NewAuthorizedSession("m.enc", cfg,
		[]string{"input"}, []string{"output"}, nil)
	if err == nil {
		if runErr := asess.Run([]ort.Value{input}, []ort.Value{output}); runErr == ort.ErrSessionDestroyed {
			_ = runErr
		}
		_ = asess.Destroy()
	}

	info := &ort.ModelAuthorizationInfo{ModuleName: "face-detect", Salt: salt}
	_ = info.ValidateModelHash(enc)
}
