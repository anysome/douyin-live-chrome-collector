# Go Testing 示例与参考

## 典型触发语句

- “给这个 Go service 补一组 table-driven test。”
- “这个 handler 要怎么用 `httptest` 验证状态码和 body？”
- “这次并发改动后，帮吾设计 `-race` 与 benchmark 方案。”
- “外部依赖太多，帮吾判断该 mock 哪些，哪些保留集成测试。”

## 推荐输入信息

开始执行前，最好提供：

- 被测对象：函数、handler、service、repository
- 输入输出契约与错误语义
- 外部依赖：DB、RPC、文件、时钟、随机数
- 这次修改的高风险点
- 期望层级：unit / integration / benchmark / race
- 现有测试风格与目录结构

## 示例输出骨架

```markdown
【测试层级】
- unit：校验金额计算与错误路径
- integration：校验 handler + service 主链路

【核心用例】
1. 正常输入
2. 边界值
3. 非法参数
4. 下游失败

【隔离策略】
- DB：stub repository
- 时间：fake clock
- HTTP：`httptest.NewRecorder`

【回归】
- 并发修改后执行 `go test -race`
- 热路径执行 `go test -bench .`
```

## 常见误区

- case name 含糊，失败后看不出哪一条挂了
- handler 测试只看状态码，不看 body / header
- benchmark 与功能测试混成一锅，读写不清
- 改并发逻辑却不跑 `-race`
