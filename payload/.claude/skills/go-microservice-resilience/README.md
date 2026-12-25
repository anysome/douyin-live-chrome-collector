# Go Microservice Resilience Skill

## 模块名称与定位

`go-microservice-resilience` 是面向 Go 微服务调用保护、故障隔离与降级恢复的高频 skill。

## 存在理由

Go 微服务最常见的问题不是功能写不出，而是下游抖动时整条链路一起塌。该 skill 用统一韧性骨架约束 timeout、retry、熔断、隔舱、降级、幂等与故障传播。

## 核心职责

- 设计 timeout budget 与 retry 边界
- 规划 circuit breaker、bulkhead、限流与降级路径
- 约束写路径幂等、补偿与去重策略
- 指导故障传播、观测与恢复演练

## 快速使用

1. 先在 `SKILL.md` 中画调用链与关键路径。
2. 读取 `references/examples.md`，复用韧性策略输出骨架。
3. 明确哪些依赖要保护，哪些能力能降级，哪些必须快速失败。
