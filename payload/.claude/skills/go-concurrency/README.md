# Go Concurrency Skill

## 模块名称与定位

`go-concurrency` 是面向 Go 项目并发建模、收敛控制与并发病灶排查的 skill。

## 存在理由

Go 项目里高并发与高吞吐需求极常见，但 goroutine、channel、锁与 context 组合稍有失手就会引发泄漏、死锁、雪崩或 data race。该 skill 用统一骨架约束并发设计与验证路径。

## 核心职责

- 选择合适的并发模型
- 约束 goroutine 生命周期与 channel 所有权
- 设计 worker pool、pipeline、fan-in/fan-out
- 指导并发陷阱定位与验证

## 快速使用

1. 先在 `SKILL.md` 中确认任务类型与并发目标。
2. 读取 `references/examples.md`，选最接近的模型骨架。
3. 补齐 cancel、close、背压、容量限制与验证方案。
