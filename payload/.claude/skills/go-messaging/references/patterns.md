# Go 消息队列模式细节

SKILL.md 设计拆分的完整代码块下沉于此，需要具体写法时复用。所有示例带中文注释，可直接改造落地。

## 客户端选型速查

| Broker | 推荐库 | 特点 | 适用 |
|--------|--------|------|------|
| Kafka | `IBM/sarama`（成熟稳）/ `twmb/franz-go`（性能好、API 现代） | 高吞吐、分区有序、日志型 | 事件流、削峰、数据管道 |
| NATS | `nats-io/nats.go`（含 JetStream） | 轻量、低延迟、内置持久化 | 微服务通信、实时推送 |
| RabbitMQ | `rabbitmq/amqp091-go` | 路由灵活、成熟 ACK 语义 | 复杂路由、任务分发 |

## sarama 生产者（幂等 + 分区键 + 同步确认）

```go
// newSyncProducer 构造幂等同步生产者。
// 幂等要求 acks=all + Idempotent=true + MaxOpenRequests=1，broker 端按 PID+序列号去重。
func newSyncProducer(brokers []string) (sarama.SyncProducer, error) {
	cfg := sarama.NewConfig()
	cfg.Producer.RequiredAcks = sarama.WaitForAll   // acks=all，所有 ISR 确认
	cfg.Producer.Idempotent = true                  // 开启幂等生产者，防重发导致重复
	cfg.Producer.Retry.Max = 5                      // 瞬时失败重试
	cfg.Net.MaxOpenRequests = 1                     // 幂等前提：单连接串行，保证顺序
	cfg.Producer.Return.Successes = true            // SyncProducer 必须开
	return sarama.NewSyncProducer(brokers, cfg)
}

// publishOrder 用业务键做分区键，保证同一订单进同一分区，从而分区内有序。
func publishOrder(p sarama.SyncProducer, orderID string, payload []byte) error {
	msg := &sarama.ProducerMessage{
		Topic: "orders",
		Key:   sarama.StringEncoder(orderID), // 相同 key hash 到同一分区
		Value: sarama.ByteEncoder(payload),
	}
	partition, offset, err := p.SendMessage(msg)
	if err != nil {
		return fmt.Errorf("send order %s: %w", orderID, err) // 交给 go-error-handling 兜
	}
	_ = partition
	_ = offset
	return nil
}
```

## sarama 消费者组（手动提交 offset + rebalance 安全）

```go
// orderConsumer 实现 sarama.ConsumerGroupHandler。
// 核心：先处理成功，再 MarkMessage；autocommit 只提交已 mark 的位点 → 至少一次语义。
type orderConsumer struct {
	handle func(context.Context, *sarama.ConsumerMessage) error
}

func (orderConsumer) Setup(sarama.ConsumerGroupSession) error   { return nil }
func (orderConsumer) Cleanup(sarama.ConsumerGroupSession) error { return nil }

func (c orderConsumer) ConsumeClaim(sess sarama.ConsumerGroupSession, claim sarama.ConsumerGroupClaim) error {
	for {
		select {
		case msg, ok := <-claim.Messages():
			if !ok { // channel 关闭意味着 rebalance，退出让新会话接管
				return nil
			}
			// 关键顺序：业务处理成功后才 mark，失败则不 mark，重启后会重投
			if err := c.handle(sess.Context(), msg); err != nil {
				// 不 mark，交由死信/重试逻辑处理（见下）；这里可继续或返回
				continue
			}
			sess.MarkMessage(msg, "") // 标记已消费，等待 autocommit 提交
		case <-sess.Context().Done(): // rebalance 或关闭，及时退出
			return nil
		}
	}
}

// runConsumerGroup 驱动消费者组，Consume 返回后需重进循环以应对 rebalance。
func runConsumerGroup(ctx context.Context, brokers, topics []string, group string, h sarama.ConsumerGroupHandler) error {
	cfg := sarama.NewConfig()
	cfg.Consumer.Offsets.Initial = sarama.OffsetOldest       // 无位点时从头
	cfg.Consumer.Offsets.AutoCommit.Enable = true            // 自动提交已 mark 的位点
	cfg.Consumer.Group.Rebalance.Strategy = sarama.NewBalanceStrategyRoundRobin()
	cg, err := sarama.NewConsumerGroup(brokers, group, cfg)
	if err != nil {
		return err
	}
	defer cg.Close()
	for {
		if err := cg.Consume(ctx, topics, h); err != nil {
			return err
		}
		if ctx.Err() != nil { // context 取消 → 优雅退出
			return ctx.Err()
		}
	}
}
```

> 陷阱：若把 `enable.auto.commit` 理解成"自动提交当前所有消息"，会在处理前就丢位点。sarama 只提交你 `MarkMessage` 过的偏移，务必"处理成功后 mark"。

## 幂等消费（去重表）

```go
// idempotentHandle 用消息唯一 ID 做去重，保证 at-least-once 投递下业务只生效一次。
// dedupeStore 可用 Redis SETNX(带 TTL) 或 DB 唯一索引实现。
func idempotentHandle(ctx context.Context, store dedupeStore, msg *sarama.ConsumerMessage, biz func(context.Context, []byte) error) error {
	msgID := headerValue(msg, "msg-id") // 生产者写入的业务幂等键
	ok, err := store.SetNX(ctx, "dedupe:"+msgID, 24*time.Hour)
	if err != nil {
		return err // 去重存储异常，不 mark，让其重投
	}
	if !ok {
		return nil // 已处理过，直接跳过（幂等）
	}
	if err := biz(ctx, msg.Value); err != nil {
		_ = store.Del(ctx, "dedupe:"+msgID) // 业务失败回滚去重标记，允许重试
		return err
	}
	return nil
}
```

## outbox 模式（DB 与 MQ 最终一致）

```go
// 思路：业务写库与"待发消息"写在同一本地事务，另起 relay 轮询 outbox 投递到 MQ。
// 避免"库写了但消息没发"或"消息发了但库回滚"的双写不一致。

// saveWithOutbox 在一个事务里同时落业务数据与 outbox 记录。
func saveWithOutbox(ctx context.Context, db *sql.DB, order Order, event []byte) error {
	tx, err := db.BeginTx(ctx, nil)
	if err != nil {
		return err
	}
	defer tx.Rollback() // 未 Commit 则回滚，二者同生共死
	if _, err := tx.ExecContext(ctx, `INSERT INTO orders(id, amount) VALUES($1,$2)`, order.ID, order.Amount); err != nil {
		return err
	}
	if _, err := tx.ExecContext(ctx,
		`INSERT INTO outbox(id, topic, payload, status) VALUES($1,$2,$3,'pending')`,
		order.ID, "orders", event); err != nil {
		return err
	}
	return tx.Commit()
}

// relayOutbox 轮询 pending 记录投递，成功后标记 sent（消费端仍需幂等去重兜底）。
func relayOutbox(ctx context.Context, db *sql.DB, p sarama.SyncProducer) error {
	rows, err := db.QueryContext(ctx,
		`SELECT id, topic, payload FROM outbox WHERE status='pending' ORDER BY created_at LIMIT 100`)
	if err != nil {
		return err
	}
	defer rows.Close()
	for rows.Next() {
		var id, topic string
		var payload []byte
		if err := rows.Scan(&id, &topic, &payload); err != nil {
			return err
		}
		if _, _, err := p.SendMessage(&sarama.ProducerMessage{
			Topic: topic, Key: sarama.StringEncoder(id), Value: sarama.ByteEncoder(payload),
		}); err != nil {
			continue // 投递失败保持 pending，下轮重试
		}
		_, _ = db.ExecContext(ctx, `UPDATE outbox SET status='sent' WHERE id=$1`, id)
	}
	return rows.Err()
}
```

## 死信队列 + 指数退避重试

```go
// handleWithDLQ 封装重试与死信兜底：本地退避重试若干次，仍失败则投递到死信 topic。
// 死信保留原始 payload + 失败原因，供人工排查或延迟重放，避免坏消息阻塞主流程。
func handleWithDLQ(ctx context.Context, msg *sarama.ConsumerMessage, dlq sarama.SyncProducer, biz func(context.Context, []byte) error) {
	const maxRetry = 3
	var lastErr error
	for attempt := 0; attempt < maxRetry; attempt++ {
		if lastErr = biz(ctx, msg.Value); lastErr == nil {
			return // 成功
		}
		backoff := time.Duration(1<<attempt) * 200 * time.Millisecond // 200ms,400ms,800ms
		select {
		case <-time.After(backoff):
		case <-ctx.Done():
			return
		}
	}
	// 重试耗尽 → 死信，携带失败原因头，便于观测
	_, _, _ = dlq.SendMessage(&sarama.ProducerMessage{
		Topic:   msg.Topic + ".DLQ",
		Key:     sarama.ByteEncoder(msg.Key),
		Value:   sarama.ByteEncoder(msg.Value),
		Headers: []sarama.RecordHeader{{Key: []byte("error"), Value: []byte(lastErr.Error())}},
	})
}
```

## NATS JetStream 简例（持久化发布 + 拉取消费）

```go
// JetStream 在 NATS 之上提供持久化与至少一次投递，Ack 控制重投。
func jetstreamPublishConsume(nc *nats.Conn) error {
	js, err := nc.JetStream()
	if err != nil {
		return err
	}
	// 声明持久化 stream，绑定 subject
	_, _ = js.AddStream(&nats.StreamConfig{Name: "ORDERS", Subjects: []string{"orders.*"}})

	// 持久化发布：PublishAsync 高吞吐，需等 PublishAsyncComplete 确认
	if _, err := js.Publish("orders.created", []byte(`{"id":"1"}`)); err != nil {
		return err
	}

	// 拉取式消费者：显式 Ack，处理失败可 Nak 触发重投
	sub, err := js.PullSubscribe("orders.*", "order-workers")
	if err != nil {
		return err
	}
	msgs, _ := sub.Fetch(10, nats.MaxWait(2*time.Second))
	for _, m := range msgs {
		if err := process(m.Data); err != nil {
			_ = m.Nak() // 失败，稍后重投
			continue
		}
		_ = m.Ack() // 成功确认，位点前移
	}
	return nil
}
```
