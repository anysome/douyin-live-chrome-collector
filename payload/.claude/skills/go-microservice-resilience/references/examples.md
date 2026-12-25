# Go Microservice Resilience 示例与参考

## 典型触发语句

- “这个 Go 微服务下游老超时，帮吾做 timeout 和 retry 策略。”
- “订单服务怕级联雪崩，帮吾补熔断、隔舱和降级方案。”
- “写接口重试后可能重复扣款，帮吾设计幂等和补偿。”
- “下游挂了以后哪些能力该降级，哪些该快速失败？”

## 推荐输入信息

开始执行前，最好提供：

- 关键调用链与依赖图
- 用户核心路径与 SLA / SLO
- 当前 timeout、retry、连接池、限流策略
- 写路径是否存在副作用与幂等要求
- 下游容量、错误类型与峰值流量
- 当前降级、缓存、只读或补偿能力

## 示例输出骨架

```markdown
【调用链】
- API -> user-service -> payment-service -> inventory-service
- 总 budget: 800ms

【保护策略】
- payment timeout: 200ms, no retry
- inventory timeout: 120ms, retry 2 次, exponential backoff
- circuit breaker: inventory 5xx > 40% 持续 30s
- bulkhead: payment pool=32

【降级】
- 推荐页失败：静态兜底
- 库存查询失败：展示只读状态
- 支付失败：快速失败，不伪造成功

【一致性】
- 幂等键：order_id + request_id
- 补偿：库存预占超时则异步释放

【验证】
- 单下游超时
- 级联超时
- 熔断恢复
- 重试去重
```

## 常见误区

- 整条链路没 budget，只在每个 client 上各自设 timeout
- 对所有错误都 retry，结果把下游打崩
- fallback 返回“成功”却没有真实完成动作
- 补偿路径没演练，只存在文档里
