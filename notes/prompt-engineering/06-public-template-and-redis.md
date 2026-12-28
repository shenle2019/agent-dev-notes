# 公共模板与 Redis 缓存：一次定义，多处复用

## 一句话说清

把「所有智能体都要遵守」的通用规则（诚实、安全、语气）抽成 `template_type=2`、`agent_name` 为空的公共模板；启动时把所有生效模板以 hash 预热进 Redis，读取时先查缓存、未命中再回源数据库。私有模板与公共模板拼成最终提示词——但这份代码里公共模板的 scene 与读取用的 key 对不上，用之前要留意。

## 要解决的问题

1. 通用规则（不许编造、注意安全）每个模板都要抄一遍吗？
2. 每次调模型都去查一次数据库，慢不慢？
3. 公共规则更新了，所有智能体怎么同步生效？
4. 公共模板和私有模板怎么拼、谁在前？
5. Redis 挂了，整个提示词系统是不是就完了？

## 知识地图

```
公共模板 template_type=2 · agent_name IS NULL · scene='common'
        ↓
启动 lifespan：load_all_effective_to_redis(db)
        ↓  所有 is_active=1 的行 → HSET prompt:templates:active
       field = {agent_name}:{scene}   /   无 agent_name → __common__:{scene}
        ↓
读取：get_template_by_agent_scene(agent, scene, db)
        ① Redis HGET（decode_responses 的 JSON 串 → dict）
        ② 未命中 / 无 Redis → 回源数据库（is_active=1）
        ↓
拼接：get_full_prompt → 公共内容 + "\n---\n" + 私有内容
```

## 核心概念

- **公共模板**：`agent_name` 为 NULL、`template_type=2`，集中存放所有智能体共用的基础规则。
- **私有模板**：`agent_name` 有值、`template_type=1`，写这个智能体独有的角色与任务。
- **缓存**：Redis hash，key 是 `prompt:templates:active`；field 是「agent:scene」，value 是 JSON。
- **缓存预热**：应用启动时（FastAPI `lifespan`）把全部生效模板写进 hash。
- **降级**：Redis 连接失败 → `use_redis=False`，之后直接查数据库。

## 流程与对比

**1) 预热（`prompt_template_service.py` 68–98 行）**

```python
templates = db.query(PromptTemplate).filter(PromptTemplate.is_active == 1).all()
pipe = self.redis_client.pipeline()
pipe.delete(self.templates_key)               # "prompt:templates:active"
for template in templates:
    field = f"{template.agent_name}:{template.scene}" if template.agent_name else f"__common__:{template.scene}"
    pipe.hset(self.templates_key, field, json.dumps({...}, ensure_ascii=False))
pipe.execute()
```

**2) 读取私有模板（100–137 行）**：先 `HGET prompt:templates:active {agent}:{scene}`，没有再从库里按 `agent_name==… and scene==… and is_active==1` 回源。

**3) 拼接（139–176 行）**：

```python
if common_content:
    return common_content + "\n---\n" + private_content
return private_content
```

公共在前、私有在后——先立通用规矩，再交代这件事怎么做。

**4) 启动处（`main.py` lifespan）**：`db = next(get_db())` → `prompt_template_manager.load_all_effective_to_redis(db)` → `finally: db.close()`。Redis 不可用时 `use_redis=False`，启动日志打印「Redis 不可用，将使用数据库查询」。

**读代码发现的一个坑：公共模板取不到**

- 预热写入时，公共模板（`agent_name` 为空）的 field 是 `__common__:{template.scene}`。种子数据里公共模板的 `scene` 是 `common`（id 65/66/81）→ 实际 key 是 `__common__:common`。
- 读取时，`get_full_prompt(agent_name, scene)` 里查的是 `__common__:{scene}`（scene 是智能体自己的场景，如 `quiz`）→ `__common__:quiz` 不存在；数据库回源用的是 `agent_name IS NULL AND scene == scene` → 也查不到（公共行 scene 为 `common`）。
- 结果：按这份种子 + 这份代码，「公共 + 私有」的拼接走不到公共段。修法二选一：种子把公共模板的 scene 设为各智能体同场景，或 `get_full_prompt` 固定按 `common` 去找公共模板。（静态读代码结论；改动前先在环境里实测确认。）

## 常见误区

- **改了模板没刷新缓存**：Redis 里还是旧值。所有写路径（新版本、回滚）之后都要调用 `load_all_effective_to_redis`。
- **公共模板里写具体任务**：公共只放通用规则（诚实、安全、格式），任务相关的放私有模板。
- **拼接顺序反了**：先公共后私有；反了会让私有规则被通用规则覆盖。
- **以为公共模板完全按 template_type 过滤**：代码的公共回源只按 `agent_name IS NULL` 与 `scene`，不看 template_type。
- **Redis 挂了就没法用**：代码有降级——`use_redis=False`，直接查库。
- **给公共模板起 `agent_name='common'`**：约定是「公共模板 agent_name 为空、scene 可为 common」；项目代码按 `agent_name IS NULL` 判公共。

## 自测（带答案）

1. 公共模板和私有模板在表里怎么区分？
   答：公共：`agent_name` 为 NULL、`template_type=2`；私有：`agent_name` 有值、`template_type=1`。
2. 预热写的 Redis key、field、value 分别是什么？
   答：key 是 `prompt:templates:active`（hash）；私有 field 是 `{agent_name}:{scene}`，公共 field 是 `__common__:{scene}`；value 是模板 JSON 串。
3. 拼接顺序是什么？
   答：公共内容在前、私有内容在后，中间以 `\n---\n` 分隔。
4. 读代码看到的公共模板坑是什么？
   答：种子公共模板的 scene 是 `common`，而读取查的是 `__common__:{智能体场景}`；DB 回源也按 scene 相等过滤，取不到公共段。
5. Redis 不可用会怎样？
   答：启动时 ping 失败 → `use_redis=False`；之后读取直接查数据库，系统仍可工作。

## 面试题

1. **为什么把提示词模板放 Redis 缓存？**
   答：模板是高频读、低频写的数据；放内存 hash 后每次组装提示词是毫秒级读取，不用每次打数据库。启动预热让第一条请求也不用等回源。
2. **缓存和数据库不一致怎么办？**
   答：所有写路径（新版本、回滚）之后调用统一的预热方法重建 hash（先 delete 再批量 hset），保证缓存是「当前所有生效模板」的快照；读时缓存未命中再回源数据库兜底。
3. **公共模板修改后，怎么让所有智能体都生效？**
   答：公共模板只存一份；改完后重新预热缓存，`get_full_prompt` 每次拼接时都会重新取公共段——所有智能体自动同步。
