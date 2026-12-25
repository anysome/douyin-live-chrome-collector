# Go Testing 模式参考

## 常用测试模式

| 模式 | 适用 | 注意 |
|------|------|------|
| table-driven | 多输入多输出逻辑 | 名称要可读 |
| `httptest` | handler / middleware | 校验状态码、header、body |
| mock / stub / fake | 外部依赖隔离 | 不要 mock 一切 |
| benchmark | 热路径与算法选择 | 保持基线可比，用 `ReportAllocs` |
| `-race` | 并发读写 | 成本高，适合关键路径 |
| `-shuffle` | 测试顺序依赖 | Go 1.17+，暴露隐式状态污染 |

## table-driven 骨架

```go
tests := []struct {
    name    string
    input   Input
    want    Output
    wantErr bool
}{
    {name: "happy path", input: ..., want: ...},
    {name: "boundary zero", input: ..., want: ...},
    {name: "invalid arg", input: ..., wantErr: true},
}
for _, tt := range tests {
    t.Run(tt.name, func(t *testing.T) {
        got, err := Fn(tt.input)
        if (err != nil) != tt.wantErr {
            t.Fatalf("err = %v, wantErr %v", err, tt.wantErr)
        }
        // 对比 got 与 tt.want
    })
}
```

要点：case name 直接表达场景，失败输出能定位到具体 case；子测试用 `t.Run` 隔离，配合 `-run` 精确执行。

## 依赖隔离手段

| 依赖 | 隔离方式 |
|------|----------|
| DB / repository | stub / fake 实现接口 |
| HTTP handler | `httptest.NewRecorder` + `httptest.NewRequest` |
| HTTP client | `httptest.NewServer` 起测试服务 |
| 时间 | 注入 clock 接口 / fake clock |
| 随机数 | 注入固定 seed 或可替换 rand 源 |

## 常见病灶

| 病灶 | 风险 | 修正方式 |
|------|------|----------|
| 所有逻辑都做成集成测试 | 慢且脆 | 下沉纯逻辑到 unit |
| table-driven 只有 happy path | 回归盲区 | 补边界与错误路径 |
| mock 过度 | 用例难维护 | 只隔离真正外部依赖 |
| benchmark 无基线 | 难判断收益 | 固定输入并记录前后对比 |
