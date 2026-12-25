# Go Project Layout 示例与参考

## 典型触发语句

- “这个 Go 项目该怎么定 `cmd/internal/pkg` 结构？”
- “我们一个仓里有多个服务和 CLI，帮吾规划多 binary 布局。”
- “shared util 越来越乱，帮吾判断哪些该进 `pkg`，哪些该留在 `internal`。”
- “想做 monorepo / `go work`，帮吾评估目录与依赖边界。”

## 推荐输入信息

开始执行前，最好提供：

- 项目类型：单服务、多服务、工具链、monorepo
- 入口点数量与 binary 列表
- 核心模块与共享代码清单
- 当前目录结构与痛点
- 发布方式：单独发布、统一发布、按 module 发布
- 协作方式：团队数、代码 owner、测试流水线

## 示例输出骨架

```markdown
【项目类型】
- 多 binary：api / worker / cli

【目录布局】
- cmd/api
- cmd/worker
- cmd/cli
- internal/order
- internal/platform
- pkg/httputil

【边界】
- `cmd`: 启动与装配
- `internal/order`: 订单业务
- `pkg/httputil`: 稳定复用 HTTP helper

【风险】
- worker 与 api 共享代码过多
- `pkg` 可能膨胀为通用垃圾场
- release pipeline 需按 binary 切分

【验证】
- `go test ./...`
- 三个 binary 都能独立 build
- import graph 无 cycle
```

## 常见误区

- 还没明确项目规模就先照抄超复杂 layout
- 所有共享代码都往 `pkg` 里丢
- 多 binary 共用一堆启动逻辑，结果改一处炸一片
- monorepo 先上 `go work`，却没画清 module 关系
