# 分布式部署（高级）

> 这是库级高级特性，CLI 主入口默认不启用。单机分流用不到本文件；只有做多节点集群、跨节点负载均衡或配置同步时才需要。

三块能力，彼此独立可按需取用：

## 1. DistributedManager + 服务注册发现

```go
registry := protoplex.NewMemoryServiceRegistry()   // 内存注册表（也可自实现 ServiceRegistry 接口）

dm := protoplex.NewDistributedManager("node-1", registry, &protoplex.DistributedConfig{
	// NodeTTL、心跳间隔、选举等参数
})
```

`DistributedManager` 负责节点注册、心跳、健康检查、（可选）领导选举。节点信息经 registry 共享。

> 注意：内置领导选举基于各节点本地视图 + 字典序，**无租约/无共识**，瞬时可能脑裂。若 leader 承担互斥职责，应外接带 TTL 的分布式锁（etcd lease / Raft），别依赖内置选举做强互斥。

## 2. 负载均衡器

到同一逻辑服务的多个后端节点间分流：

```go
lb := protoplex.NewRoundRobinLoadBalancer()          // 轮询
lb := protoplex.NewLeastConnectionsLoadBalancer()    // 最少连接
lb := protoplex.NewConsistentHashLoadBalancer()      // 一致性哈希（会话亲和）
lb := protoplex.NewWeightedRoundRobinLoadBalancer()  // 加权轮询

node, err := lb.Select(ctx, nodes, request)          // 从健康节点中选一个
lb.UpdateStats(nodeID, latency, success)             // 回报统计（最少连接/加权需要）
```

各均衡器实现统一接口（`Select` / `UpdateStats` / `Algorithm`）。`LeastConnections` 依赖调用方在连接结束时回调 `UpdateStats` 减计数，**务必保证回调必达**，否则计数只增导致节点被"饿死"。

## 3. 分布式配置管理

跨节点同步配置变更：

```go
store := protoplex.NewMemoryConfigStore()   // 内存存储（也可自实现 ConfigStore）

dcm := protoplex.NewDistributedConfigManager("node-1", store, &protoplex.ConfigManagerConfig{
	// SyncInterval、校验器、应用器等
})
if err := dcm.Start(); err != nil { log.Fatal(err) }
defer dcm.Stop()

dcm.Set(ctx, "server.max_connections", 20000, nil)
val, err := dcm.Get(ctx, "server.max_connections")
dcm.Delete(ctx, "obsolete.key")
```

可注入 `NewDefaultConfigValidator()` 校验、`NewDefaultConfigApplicator()` 应用变更。

## 组合形态

典型集群节点 = 本地 `ProtocolManager`（做分流）+ `DistributedManager`（做成员/健康）+ 负载均衡器（多后端选路）+ 可选 `DistributedConfigManager`（配置同步）。参考仓库 `example/config_management/` 里的集成示例。

> 该子系统仍在演进，接口与语义可能变动。接入前建议到当前 workspace 搜 `distributed_manager.go` / `service_registry.go` / `config_manager.go` 核对最新签名与行为。
