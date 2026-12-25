# Go Scheduler Worker 示例与参考

## 典型触发语句

- “这个 Go 服务要跑定时对账，帮吾设计 scheduler、补跑和失败重试。”
- “后台 worker 老积压，帮吾分析是并发不足、下游太慢还是没有背压。”
- “任务会触发多个通知与缓存刷新，帮吾拆成调度 + 事件总线方案。”
- “服务发布时后台任务经常被打断，帮吾补 graceful shutdown 与恢复策略。”

## 推荐输入信息

开始执行前，最好提供：

- 任务类型：cron、延迟任务、队列消费、批处理、事件驱动
- 触发频率、单次耗时、峰值并发与容忍延迟
- 幂等键、重复执行容忍度、重试次数与补偿策略
- 是否已有任务库：`darkit/cron`、自研 scheduler、消息队列、worker pool
- 是否需要发布异步事件、通知多个下游、审计或回写状态
- shutdown 约束、SLO、监控指标、补跑入口与人工运维要求

## 复用判断速表

| 场景 | 优先 skill | 原因 |
|------|------------|------|
| 已使用 `github.com/darkit/cron` | `skills/darkit/cron/SKILL.md` | 直接复用运行时控制、历史、监控、dashboard |
| 定时任务执行后要广播多个异步处理器 | `skills/darkit/eventbus/SKILL.md` | 用 topic / subscriber 解耦后续 fan-out |
| 只是在 Go 项目里梳理通用 scheduler / worker 架构 | 当前 skill | 聚焦任务模型、并发、背压、幂等与 shutdown |
| 需要比较 cron、queue、worker pool 取舍 | 当前 skill | 先做通用设计，再决定是否落到具体库 |

## 示例输出骨架

```markdown
【任务类型】
- 定时对账 + 异步补偿 worker
- 触发频率: 每 5 分钟

【复用决策】
- scheduler: `darkit/cron`
- event fan-out: `darkit/eventbus`
- 原因: 需要 Pause/Resume + 多订阅者解耦

【任务模型】
- job: reconcile-orders
- 幂等键: biz_date + shard_id
- timeout: 2m
- retry: 3 次，指数退避
- 失败去向: dead letter + 人工补跑

【执行模型】
- scheduler 只负责投递任务
- worker 并发: 8
- queue 长度: 200
- backpressure: 队列满时拒绝并告警

【运维】
- metrics: run_count / fail_count / queue_depth / duration_p95
- 日志字段: job_name / run_id / shard / retry / result
- 控制: pause、resume、rerun、graceful stop

【验证】
- happy path
- duplicate trigger
- timeout
- panic recovery
- restart recovery
```

## 常见误区

- 把“定时触发”和“任务执行”塞进同一层，导致扩展与补偿都很痛
- 没有幂等键，只能祈祷任务别重复跑
- 只加 worker 数，不做背压与限速，把数据库和下游一起压垮
- shutdown 时直接退出进程，导致任务半执行、状态不一致
- 明明已经在用 `darkit/cron` 或 `darkit/eventbus`，还额外自造一层重复控制逻辑
