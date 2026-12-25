# Go 消息队列示例与参考

## 典型触发语句

- “帮吾用 sarama 搭一套 Kafka 生产者和消费者组。”
- “这个消费者偶尔重复处理，怎么做幂等消费和去重？”
- “订单写库要发消息，怎么保证 DB 和 Kafka 一致？（outbox）”
- “消息处理失败一直卡住，帮吾加死信队列和退避重试。”
- “选 Kafka、NATS 还是 RabbitMQ？投递语义要 exactly-once。”
- “用 NATS JetStream 做持久化的事件通知。”

## 推荐输入信息

开始执行前，最好提供：

- Broker 选型或约束：Kafka / NATS(JetStream) / RabbitMQ，是否已有集群
- 投递语义要求：at-least-once / at-most-once / exactly-once（决定去重与 ACK 策略）
- 吞吐与延迟量级：QPS、消息大小、可容忍延迟
- 有序性要求：全局有序、分区内有序、无所谓
- 消费并发模型：消费者组数量、单实例并发度
- 一致性边界：是否涉及 DB 双写（决定是否上 outbox）
- 失败处理预期：重试次数、退避策略、死信是否需要人工介入

## 示例输出骨架

```markdown
【选型】Kafka（sarama）— 高吞吐 + 分区内有序，满足事件流场景

【投递语义】at-least-once + 消费端幂等去重 → 逼近 exactly-once effect

【生产者】
- acks=all + Idempotent，防重发重复
- 业务键做分区 key，保证同订单有序

【消费者组】
- 手动 mark，处理成功后再提交 offset
- rebalance 时监听 session.Context().Done() 及时退出
- 单实例按分区并发，去重表兜重复

【可靠投递】
- outbox：业务写库 + outbox 同事务，relay 轮询投递
- 死信：重试 3 次退避（200/400/800ms），耗尽入 orders.DLQ

【验证】正常投递 / broker 抖动重发 / 消费失败重试 / 死信落盘 / rebalance
```

## 常见误区

- **依赖自动提交 offset 却在处理前提交** → broker 重启丢消息。正解：处理成功后才 `MarkMessage`。
- **消费不幂等** → at-least-once 下必然出现重复处理。正解：唯一键去重表（Redis SETNX / DB 唯一索引）。
- **无死信队列** → 坏消息无限重试，阻塞整个分区。正解：重试耗尽转死信 topic，主流程继续。
- **DB 与 MQ 双写不加 outbox** → 库成功消息失败（或反之）导致状态不一致。正解：outbox 同事务 + relay。
- **误信 exactly-once 是"银弹"** → Kafka 事务成本高、跨系统难保证。正解：at-least-once + 幂等，工程上更稳。
- **分区 key 用随机值** → 破坏有序性。正解：用业务实体 ID 做 key。
