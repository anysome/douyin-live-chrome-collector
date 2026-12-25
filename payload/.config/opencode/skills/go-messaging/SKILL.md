---
name: go-messaging
description: Go 消息队列开发模板。覆盖 Kafka/NATS/RabbitMQ 客户端、生产者/消费者组、可靠投递、幂等消费、死信队列、outbox 模式。当用户提到 Go 消息队列、Kafka、sarama、NATS、JetStream、RabbitMQ、amqp、消费者组、可靠投递、outbox、死信队列时路由到此。
license: MIT
user-invocable: false
disable-model-invocation: false
---

# 符箓模板 · Go Messaging

## 适用场景

| 场景 | 触发词 | 目标 |
|------|--------|------|
| 异步解耦 | 消息队列、MQ、异步 | 服务间解耦，削平调用链 |
| 事件驱动 | 事件、event、发布订阅 | 领域事件广播与消费 |
| 削峰填谷 | 削峰、限流、buffer | 用队列缓冲突发流量 |
| 跨服务通信 | Kafka、NATS、RabbitMQ | 可靠传递跨服务消息 |

## 核心原则

```yaml
投递语义:
  - 先定语义再写代码：at-most / at-least / exactly-once
  - 工程默认 at-least-once + 消费端幂等，逼近 exactly-once effect
  - 有序性靠分区 key（业务实体 ID），不要用随机值
消费可靠:
  - 消费者必须幂等，用唯一键去重兜重复
  - 处理成功后才提交 offset，绝不处理前提交
  - 失败有死信兜底，坏消息不阻塞主流程
一致性:
  - DB 与 MQ 双写用 outbox 同事务，避免状态漂移
```

## 协同技能

- `go-error-handling`：重试分类、退避策略、死信错误语义
- `go-concurrency`：消费者组并发消费、worker pool、goroutine 生命周期
- `go-context`：消费循环用 context 控制生命周期与 rebalance 退出
- `darkit-eventbus`：进程内事件 vs 分布式 MQ 的选型边界

## 标准 workflow

```text
1. 选 broker（Kafka / NATS / RabbitMQ），明确吞吐、有序、延迟约束
2. 定投递语义（at-least / exactly-once），决定 ACK 与去重策略
3. 生产者：分区键、批量、acks、幂等
4. 消费者组：offset 提交时机、并发度、rebalance 安全
5. 死信 + 退避重试兜底坏消息
6. 涉及 DB 双写则上 outbox 保最终一致
```

## 示例与参考

典型触发语句、推荐输入、输出骨架与常见误区见 [references/examples.md](references/examples.md)。sarama 生产者/消费者组、手动 offset、幂等去重、outbox、死信退避、NATS JetStream 完整代码见 [references/patterns.md](references/patterns.md)。

## 设计拆分

以下为问题清单，具体写法下沉 patterns.md。

1. **客户端选型**：Kafka（`IBM/sarama` 稳 / `twmb/franz-go` 现代）、NATS（`nats.go` + JetStream）、RabbitMQ（`amqp091-go`）。选型速查表见 patterns.md。
2. **生产者**：分区策略（业务键 hash）、批量、`acks=all`、幂等生产者（Idempotent + MaxOpenRequests=1）。
3. **消费者组**：消费者组分配、offset 提交时机（处理后 mark）、rebalance 退出、单实例并发。
4. **可靠投递**：at-least-once 为默认，exactly-once 成本高；消费端去重表（Redis SETNX / DB 唯一索引）。
5. **outbox 模式**：业务写库与 outbox 同一本地事务，relay 轮询投递，保证 DB 与 MQ 一致。
6. **死信队列 / 重试**：本地退避重试若干次，耗尽转 `.DLQ` topic，携失败原因，主流程不阻塞。

## 检查清单

- [ ] 投递语义已确定，去重与 ACK 策略与之匹配
- [ ] 生产者分区 key 用业务实体 ID，有序性有保证
- [ ] offset 在业务处理成功后才提交
- [ ] 消费逻辑幂等，有唯一键去重
- [ ] 死信队列 + 退避重试已就位
- [ ] DB 双写场景已评估是否需要 outbox
- [ ] 消费循环用 context 控制，rebalance/关闭能干净退出

## 常见病灶

| 病灶 | 风险 | 修正方式 |
|------|------|----------|
| 自动提交 offset 在处理前生效 | broker 重启丢消息 | 处理成功后才 `MarkMessage` |
| 消费不幂等 | 重复投递被重复处理 | 唯一键去重表兜底 |
| 无死信队列 | 坏消息无限重试阻塞分区 | 重试耗尽转 DLQ |
| DB 与 MQ 裸双写 | 状态不一致 | outbox 同事务 + relay |
| 分区 key 用随机值 | 破坏分区内有序 | 用业务 ID 做 key |

## 输出模板

```text
【选型】broker + 库 + 选型理由
【投递语义】at-least/exactly-once + 去重策略
【生产者】分区 key + acks + 幂等
【消费者组】offset 提交时机 + 并发 + rebalance
【可靠投递】outbox + 死信 + 退避重试
【验证】正常投递 / 重发 / 消费失败 / 死信 / rebalance
```
