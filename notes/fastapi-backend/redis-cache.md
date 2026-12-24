# Redis 缓存：Cache-Aside 与失效

## 一句话说清

缓存就是「把慢查询的结果临时放在内存里」。最常用的写法是 **Cache-Aside**：读 → 先查缓存 → 未命中查库并回填（带 TTL）；写 → **先改数据库，再删缓存**。缓存只能是加速器，**缓存挂了应用也得能跑**。

## 要解决的问题

1. 查用户、查配置、查热点数据每次都打库太慢，怎么加缓存？
2. 写了数据以后缓存里还是旧的，怎么保证一致？
3. 缓存键怎么设计、TTL 设多长？
4. Redis 挂了接口是不是就全 500？
5. 缓存穿透、击穿、雪崩怎么防？

## 知识地图

- 读写模式：Cache-Aside（旁路缓存）
- 键设计：`业务:{id}` / `user:{id}`
- 失效与一致性：删缓存（不是先删再写）
- TTL 与过期
- Redis 客户端的容错封装
- 三大缓存问题：穿透 / 击穿 / 雪崩
- 用 Redis 做限流

## 读写流程（Cache-Aside）

```text
读：
  value = redis.get(key)
  if value: return json.loads(value)          # 命中
  value = db.query(...)                       # 未命中 → 查库
  if value is None:
      redis.setex(key, 60, "")                # 可选：缓存空值防穿透（短 TTL）
      return None
  redis.setex(key, ttl, json.dumps(value, ensure_ascii=False))
  return value

写：
  db.update(...); db.commit()
  redis.delete(key)                           # 先写库，再删缓存
```

- 为什么是**删缓存**而不是改缓存？删了下次读自然回填最新的；改缓存容易在并发下被旧值覆盖。
- 为什么「先写库再删缓存」？反过来先删缓存、写库还没完成时有读请求，会把旧值又回填进去。
- 删缓存仍可能失败（比如 Redis 超时）→ 兜底是 TTL，等它自然过期。
- 需要强一致的地方别指望缓存：直接用数据库，或加版本号/双删延迟。

## 键设计与 TTL

```python
CACHE_KEY = "user:{user_id}"
CACHE_TTL = 300          # 5 分钟
```

| 内容 | 建议 TTL |
| --- | --- |
| 用户资料、会话信息 | 60–300 秒 |
| 配置类 | 更长，可配合主动失效 |
| 热点列表/排行榜 | 按业务容忍度，10 秒–5 分钟 |
| 空值（防穿透） | 短，30–60 秒 |

- 键带前缀：`user:42`、`user:42:roles`，按业务命名，避免冲突。
- 值用 JSON 字符串（`json.dumps(ensure_ascii=False)`）；Redis 只存 bytes/str。

## 项目里的 Redis 客户端：容错最重要

```python
# app/core/redis_client.py
class RedisClient:
    def __init__(self, host, port, db, password):
        self.client = redis.Redis(host=host, port=port, db=db, password=password,
                                  decode_responses=True)

    def get_json(self, key: str) -> dict | None:
        try:
            raw = self.client.get(key)
            return json.loads(raw) if raw else None
        except Exception as exc:
            logger.warning(f"Redis 读取失败 key={key}: {exc}")
            return None                     # 不抛，降级成「没缓存」

    def set_json(self, key: str, value, ttl: int) -> None:
        try:
            self.client.setex(key, ttl, json.dumps(value, ensure_ascii=False))
        except redis.RedisError as exc:
            logger.warning(f"Redis 写入失败 key={key}: {exc}")

    def hgetall(self, key): ...
    def hset(self, key, mapping, ttl=None): ...
    def delete(self, key): ...
```

- **异常只记 warning 不抛**：Redis 挂了就当缓存没命中，继续走数据库，接口不挂。
- `decode_responses=True` 读出来是 str，方便 JSON 反序列化。
- `setex` 是一次性「设值 + 过期」，别分两步（中间挂了会留下永久键）。

## 三大缓存问题

| 问题 | 现象 | 对策 |
| --- | --- | --- |
| **穿透** | 查一个不存在的 id，每次都打到库 | 缓存空值（短 TTL）、布隆过滤器、参数校验（id>0） |
| **击穿** | 某个热点 key 刚好过期，大量请求同时打到库 | 互斥锁/单飞（只让一个请求回填）、逻辑过期不设 TTL、提前刷新 |
| **雪崩** | 大批 key 同一时刻过期 / Redis 整体宕机 | TTL 加随机抖动、多级缓存、限流与熔断降级 |

## 用 Redis 做限流（对比内存版）

- 内存版 `rate_limit_dep(limit, window_seconds, key_prefix)`：固定窗口 + 锁，进程内有效，**多进程/多实例各算各的**。
- Redis 版：`INCR key`（第一次 `EXPIRE key window`），`count > limit` → 429；天然跨进程共享。
- 区别一句话：**单进程够用就不必上 Redis；多实例必须共享计数**。

## 常见误区

- **读时没命中就不回填**：永远在查库，缓存没意义。
- **写库后改缓存而不是删缓存**：并发下旧值覆盖新值。
- **缓存永不过期**：脏数据永远留在里面。
- **Redis 异常直接冒泡**：缓存一抖动，接口全 500。
- **缓存里放全量对象/大 key**：序列化慢、内存涨。
- **缓存敏感数据不加密、不设 TTL**：隐私风险。

## 自测（带答案）

1. **Cache-Aside 写的顺序？** 先更新数据库，再删除缓存（Delete）。
2. **为什么缓存客户端要吞掉异常？** 缓存是加速器不是依赖，挂了应降级到数据库而非让请求失败。
3. **缓存穿透和击穿的区别？** 穿透是查不存在的数据；击穿是热点 key 过期瞬间大量并发落到库上。
4. **TTL 为什么要加随机抖动？** 防止大批 key 同时过期造成雪崩。
5. **多实例部署时内存限流有什么问题？** 每个实例各自计数，实际总流量是 limit × 实例数。

## 面试题

- Q：缓存和数据库如何保持一致？ A：Cache-Aside 先写库再删缓存；容忍短暂不一致用 TTL；强一致要加版本号/延迟双删/分布式锁，或直接不走缓存。
- Q：Redis 挂了怎么办？ A：客户端捕获异常降级直查数据库，配熔断/限流，恢复后自然回填。
- Q：为什么用 Redis 做限流而不是内存？ A：Redis 是跨实例共享存储、原子自增；内存版只在单进程有效。
