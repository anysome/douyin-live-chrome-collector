---
name: go-testing
description: Go 测试开发模板。覆盖 table-driven test、httptest、mock/stub、benchmark、race、回归策略与测试分层。当用户提到 Go 测试、table-driven、httptest、benchmark、race、mock、回归测试时路由到此。
license: MIT
user-invocable: false
disable-model-invocation: false
---

# 符箓模板 · Go Testing

## 适用场景

| 场景 | 触发词 | 目标 |
|------|--------|------|
| 单元测试 | go test、unit test、table-driven | 用最小样例覆盖核心分支 |
| HTTP/RPC 测试 | httptest、handler、client | 稳定验证接口行为与错误路径 |
| 隔离依赖 | mock、stub、fake、test double | 控制外部依赖与副作用 |
| 性能与稳定性 | benchmark、race、regression | 捕获性能退化与并发隐患 |

## 核心原则

```yaml
分层:
  - 单元测试优先验证纯逻辑
  - 集成测试只覆盖关键依赖链
  - benchmark 与 race 是补充，不替代正确性测试
稳定性:
  - 测试输入可重复
  - 时间、随机数、外部依赖要可控
  - 失败输出要能直接定位原因
收益:
  - 先覆盖最关键分支与回归点
  - 用 table-driven 减少重复样板
  - 测试名直接表达场景与预期
```

## Go 版本注意

- **Go 1.22+**：`testing.B.ReportMetric` 自定义 benchmark 指标（可脱离 ns/op 直接报告 MB/s、allocs/op）
- **Go 1.21+**：标准库 `slices` / `maps` 取代大量手写 helper（`slices.Equal` / `maps.Clone`）
- **Go 1.17+**：`go test -shuffle=on` 暴露隐式测试顺序依赖；CI 默认开启
- **Go 1.16+**：`t.TempDir()` 自动清理（取代 `ioutil.TempDir` + `defer os.RemoveAll`）

## 协同技能

- `go-error-handling`：错误路径测试、sentinel error 判断
- `go-concurrency`：`-race` 检测、并发测试策略
- `go-http-service`：`httptest`、handler/middleware 测试

## 标准 workflow

```text
1. 确定测试层级：unit / integration / benchmark / race regression
2. 先列输入、预期输出、错误路径与边界条件
3. 选择 table-driven / httptest / mock/stub 等策略
4. 隔离外部依赖，控制时间、随机数、网络与存储副作用
5. 补 benchmark / race / 回归用例验证修改没有暗伤
```

## 示例与参考

触发语句、推荐输入、输出骨架、常见误区见 [references/examples.md](references/examples.md)；测试模式表、table-driven 骨架、依赖隔离手段见 [references/patterns.md](references/patterns.md)。

## 设计拆分

### 1. 先定层级

- unit：纯逻辑与最小依赖
- integration：关键依赖链与真实交互
- end-to-end：少量高价值主链路
- benchmark：性能基线与改动对比
- race：并发安全回归

### 2. 常用测试模式

table-driven / `httptest` / mock-stub-fake / benchmark / `-race` / `-shuffle` 各自适用与注意点，以及 table-driven 骨架、依赖隔离手段见 [references/patterns.md](references/patterns.md)。

### 3. 回归策略

至少明确：

- 这次修改最容易破哪条主链路
- 是否需要补错误路径与边界值
- 是否需要 benchmark 对比修改前后
- 是否涉及 goroutine / map / cache 等 race 高风险点

## 检查清单

- [ ] 测试层级与覆盖目标已明确
- [ ] table-driven 输入、预期与 case name 已固定
- [ ] 外部依赖、时间、随机数已可控
- [ ] HTTP / RPC 测试已校验状态码、body、错误路径
- [ ] benchmark / race / 回归用例是否需要已判断
- [ ] 测试失败输出能直接定位问题

## 常见病灶

所有逻辑都做成集成测试、table-driven 只有 happy path、mock 过度、benchmark 无基线等典型病灶与修正方式见 [references/patterns.md](references/patterns.md)。

## 输出模板

```text
【层级】unit / integration / benchmark / race
【用例】happy path + boundary + error path
【依赖隔离】mock / stub / fake / httptest
【回归】本次修改高风险点 + 补测策略
【验证】go test / -race / -bench
```
