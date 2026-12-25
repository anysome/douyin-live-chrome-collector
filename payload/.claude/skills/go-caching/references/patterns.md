# Go Caching 模式细节

SKILL.md 设计拆分的完整代码块下沉于此，需要具体写法时复用。所有代码带中文注释，导入路径以实际版本为准。

## 1. 本地缓存

### sync.Map（读多写少、无 TTL 淘汰）

```go
// TTLCache 是基于 sync.Map 的极简带过期本地缓存，
// 适合键有限、读多写少、能容忍惰性删除的场景。
type TTLCache struct {
	m   sync.Map // key -> entry
	ttl time.Duration
}

type entry struct {
	val      any
	expireAt time.Time
}

// Get 命中且未过期才返回 ok=true；过期项惰性删除。
func (c *TTLCache) Get(key string) (any, bool) {
	v, ok := c.m.Load(key)
	if !ok {
		return nil, false
	}
	e := v.(entry)
	if time.Now().After(e.expireAt) {
		c.m.Delete(key) // 惰性删除，不阻塞读路径
		return nil, false
	}
	return e.val, true
}

// Set 写入并按固定 TTL 计算过期时间。
func (c *TTLCache) Set(key string, val any) {
	c.m.Store(key, entry{val: val, expireAt: time.Now().Add(c.ttl)})
}
```

### ristretto（TinyLFU、按成本淘汰、高并发首选）

```go
import "github.com/dgraph-io/ristretto"

// NumCounters 建议为峰值缓存条目数的 10 倍（TinyLFU 频率估计需要）；
// MaxCost 是缓存总成本上限（此处按字节数计），BufferItems 固定 64。
cache, err := ristretto.NewCache(&ristretto.Config{
	NumCounters: 1e7,     // 1000 万计数器
	MaxCost:     1 << 30, // 1GB 成本上限
	BufferItems: 64,
})
if err != nil {
	log.Fatalf("init ristretto: %v", err)
}

// Set 的第三个参数是 cost（成本），可传近似字节数；带 TTL 用 SetWithTTL。
cache.SetWithTTL("user:42", user, int64(len(payload)), 5*time.Minute)
cache.Wait() // 写入是异步的，测试或强一致读前需 Wait

if v, ok := cache.Get("user:42"); ok {
	_ = v.(*User)
}
```

### hashicorp/golang-lru（严格 LRU、泛型，Go 1.18+）

```go
import lru "github.com/hashicorp/golang-lru/v2"

// 泛型 LRU，容量满时淘汰最久未使用项；类型安全无需断言。
c, _ := lru.New[string, *User](1024)
c.Add("user:42", user)
if u, ok := c.Get("user:42"); ok {
	_ = u // 已是 *User，无需类型断言
}
// 需要过期用 expirable.NewLRU(size, onEvict, ttl)
```

## 2. 分布式缓存（go-redis 连接池 / pipeline）

```go
import "github.com/redis/go-redis/v9"

// 连接池与超时是分布式缓存的可靠性底座，必须显式配置。
rdb := redis.NewClient(&redis.Options{
	Addr:         "127.0.0.1:6379",
	PoolSize:     50,                     // 连接池大小，按并发估算
	MinIdleConns: 10,                     // 预热空闲连接
	DialTimeout:  3 * time.Second,
	ReadTimeout:  2 * time.Second,        // 防止慢查询悬挂
	WriteTimeout: 2 * time.Second,
})

// Pipeline 批量下发，把 N 次 RTT 压成 1 次，热点批量读写必用。
pipe := rdb.Pipeline()
for _, id := range ids {
	pipe.Get(ctx, "user:"+id) // 命令入队，不立即发送
}
cmds, err := pipe.Exec(ctx) // 一次网络往返执行全部
if err != nil && err != redis.Nil {
	return fmt.Errorf("pipeline exec: %w", err)
}
_ = cmds
```

## 3. 缓存模式：cache-aside 完整例

```go
// GetUser 是标准 cache-aside（旁路缓存）：先查缓存，miss 回源 DB 再回填。
// 所有 Redis / DB 调用都带 ctx，超时由上游 context 统一约束。
func (s *UserService) GetUser(ctx context.Context, id string) (*User, error) {
	key := "user:" + id

	// 1. 查缓存
	val, err := s.rdb.Get(ctx, key).Bytes()
	if err == nil {
		var u User
		if json.Unmarshal(val, &u) == nil {
			return &u, nil // 命中直接返回
		}
	} else if err != redis.Nil {
		return nil, fmt.Errorf("cache get: %w", err) // 非 miss 的错误要上抛
	}

	// 2. miss 回源 DB
	u, err := s.repo.FindByID(ctx, id)
	if err != nil {
		return nil, err
	}

	// 3. 回填缓存，TTL 带随机抖动防雪崩（见第 6 节）
	if b, e := json.Marshal(u); e == nil {
		s.rdb.Set(ctx, key, b, jitterTTL(5*time.Minute))
	}
	return u, nil
}
```

## 4. 防击穿：singleflight 收敛并发回源

```go
import "golang.org/x/sync/singleflight"

// group 保证同一 key 的并发回源只执行一次，其余 goroutine 共享结果，
// 专治热点 key 过期瞬间大量请求同时打到 DB（缓存击穿）。
var group singleflight.Group

func (s *UserService) GetUserSF(ctx context.Context, id string) (*User, error) {
	key := "user:" + id
	if b, err := s.rdb.Get(ctx, key).Bytes(); err == nil {
		var u User
		if json.Unmarshal(b, &u) == nil {
			return &u, nil
		}
	}

	// Do：并发调用同一 key 时，只有一个真正执行 fn，其余等待其结果。
	v, err, _ := group.Do(key, func() (any, error) {
		u, err := s.repo.FindByID(ctx, id) // 只有一个 goroutine 打到 DB
		if err != nil {
			return nil, err
		}
		if b, e := json.Marshal(u); e == nil {
			s.rdb.Set(ctx, key, b, jitterTTL(5*time.Minute))
		}
		return u, nil
	})
	if err != nil {
		return nil, err
	}
	return v.(*User), nil
}
```

## 5. 防穿透：布隆过滤器 + 空值缓存

```go
import "github.com/bits-and-blooms/bloom/v3"

// filter 预置所有合法 ID，拦截查询不存在键的穿透攻击（请求直击 DB）。
// n=预估元素数，fp=可接受误判率；有误判但无漏判（不存在一定判不存在）。
var filter = bloom.NewWithEstimates(1_000_000, 0.01)

func (s *UserService) GetSafe(ctx context.Context, id string) (*User, error) {
	// 1. 布隆过滤器前置：一定不存在的键直接拒绝，不碰缓存与 DB
	if !filter.TestString(id) {
		return nil, ErrNotFound
	}

	// 2. 缓存空值兜底：DB 也查不到时，写一个短 TTL 空标记，
	//    防止布隆误判放过的键反复穿透。
	key := "user:" + id
	if v, err := s.rdb.Get(ctx, key).Result(); err == nil {
		if v == "" { // 空值标记
			return nil, ErrNotFound
		}
		var u User
		if json.Unmarshal([]byte(v), &u) == nil {
			return &u, nil
		}
	}

	u, err := s.repo.FindByID(ctx, id)
	if errors.Is(err, ErrNotFound) {
		s.rdb.Set(ctx, key, "", 1*time.Minute) // 空值短 TTL，避免长期占位
		return nil, ErrNotFound
	}
	if err != nil {
		return nil, err
	}
	if b, e := json.Marshal(u); e == nil {
		s.rdb.Set(ctx, key, b, jitterTTL(5*time.Minute))
	}
	return u, nil
}
```

## 6. 防雪崩：随机 TTL 抖动

```go
// jitterTTL 在基础 TTL 上叠加 ±10% 随机抖动，
// 打散大批缓存的过期时刻，避免同一秒集体失效引发雪崩。
func jitterTTL(base time.Duration) time.Duration {
	delta := time.Duration(rand.Int63n(int64(base) / 5)) // 0 ~ 20% base
	return base - base/10 + delta                          // base ±10%
}
```

多级缓存（L1 本地 + L2 Redis）也能抗雪崩：L2 整体故障时，L1 仍能扛住部分热点读，配合熔断降级到 DB 直读。

## 7. 缓存一致性：延迟双删

```go
// UpdateUser 用延迟双删保证强一致场景下的缓存正确性：
// 先删一次挡住旧读，更 DB 后延迟再删一次，覆盖并发读回填的脏数据窗口。
func (s *UserService) UpdateUser(ctx context.Context, u *User) error {
	key := "user:" + u.ID

	// 1. 更 DB 前先删缓存，防止旧值继续被命中
	s.rdb.Del(ctx, key)

	// 2. 更新 DB（权威真理源）
	if err := s.repo.Update(ctx, u); err != nil {
		return err
	}

	// 3. 删缓存（先更 DB 后删缓存，而非更新缓存——避免并发写覆盖出脏值）
	s.rdb.Del(ctx, key)

	// 4. 延迟二次删除：盖住"步骤1删除后、步骤2完成前"被并发读回填的脏数据。
	//    延迟时长应略大于一次读回源耗时。生产建议用消息队列/延迟任务而非裸 goroutine。
	go func() {
		time.Sleep(500 * time.Millisecond)
		s.rdb.Del(context.Background(), key) // 用独立 ctx，不受请求 ctx 取消影响
	}()
	return nil
}
```

删除失败要有补偿：可将失败的 key 投递到重试队列，或订阅 DB binlog（如 canal）异步失效，兜住极端时序。
