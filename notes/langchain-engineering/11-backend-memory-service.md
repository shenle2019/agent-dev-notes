# 记忆层实战：三层记忆与一个统一入口

## 一句话说清

后端把「记什么」拆成三层——**InstantMemory（短期，查库）/ WorkingMemory（工作，Redis）/ LongTermMemory（长期，画像）**——由 `MemoryService.load_context()` 统一组装成 `history_messages` 交给提示词层。

## 要解决的问题

1. 每轮对话都要重新查全量历史吗？历史太长怎么办？
2. Redis 挂了，记忆还能用吗？
3. 「工作记忆」「滚动摘要」是什么，什么时候触发？
4. 三层记忆由谁先谁后，怎么合并？

## 知识地图

```
MemoryService(db)
  ├─ InstantMemory(db)     短期：MySQL 当前会话最近问答 → LangChain 消息列表
  │                           _fit_char_budget 按字符预算裁剪（MAX_HISTORY_CHARS = 8000）
  ├─ WorkingMemory(redis, ttl)  工作：Redis hash  memory:working:{user_id}:{session_id}
  │                              raw（最近 MESSAGES_TO_KEEP_IN_RAW = 6 条）+ summary（≤500 字）
  │                              超预算 → quick_summarize 滚动摘要
  └─ LongTermMemory(db)    长期：用户画像 / 长期记忆（异步更新）
        │
  load_context(user_id, session_id, before_message_id,
               session_model=None, query="", agent_role="general_assistant",
               enable_long_term=None, profile_limit=6) -> dict {history_messages, ...}
```

## 核心概念

| 概念 | 说明 |
| --- | --- |
| InstantMemory | 短期记忆：从 MySQL 读当前会话最近问答，转成 LangChain 消息 |
| WorkingMemory | 工作记忆：Redis 里的 `{raw, summary}`，支持任务恢复、压缩 token |
| LongTermMemory | 长期记忆：用户画像等；`submit_profile_update_async` 后台异步更新 |
| 字符预算 | `MAX_HISTORY_CHARS = 8000`：最终进 Prompt 的历史字符上限 |
| 保留条数 | `MESSAGES_TO_KEEP_IN_RAW = 6`：工作记忆保留的最近消息数 |
| 摘要上限 | `MAX_SUMMARY_CHARS = 500`：滚动摘要最大字符 |
| TTL | Redis 键过期时间；每次 `get` 命中会 `expire` 续期 |
| 统一入口 | `MemoryService.load_context()`：调用方只问它要 `history_messages` |

## 流程与对比

**短期读取（InstantMemory）**

```python
# 读取 → 转换成 LangChain 消息；按字符预算从最老成对裁剪（保证 user/assistant 不错位）
class InstantMemory:
    def __init__(self, db): ...
    def load(self, user_id, session_id, before_message_id): ...
    def _fit_char_budget(self, rows_desc): ...
```

**工作记忆（WorkingMemory）**

```python
key = f"memory:working:{user_id}:{session_id}"
{"raw": [ {"role": "user"/"assistant", "content": "..."} ... ], "summary": "..."}
```

- `get()`：Redis 不可用或数据坏了 → 返回 `{"raw": [], "summary": ""}`（**降级不报错**）。
- `append_turn()`：追加一轮；当 `raw` 超出字符预算 → 把旧消息交给 `quick_summarize` 合并进 `summary`，只保留最近的消息。
- `quick_summarize()`：调 `get_chat_model("deepseek")`，提示词要求「合并为一句 500 字以内中文摘要，保留任务主题与关键信息，只输出摘要」。
- `clear()`：任务完成或切换话题时主动清。

**三层怎么合起来**

| 层 | 存储 | 作用 | 失效兜底 |
| --- | --- | --- | --- |
| 短期 | MySQL 会话消息 | 保住当前会话的最近上下文 | 正常读库 |
| 工作 | Redis（TTL） | 任务恢复 + 摘要压缩 | 返回空结构 |
| 长期 | 数据库画像 | 跨会话的记忆 | 异步、可关 `enable_long_term` |

**裁剪的两次机会**：数据库候选集级的 `_fit_char_budget`（先裁）→ prompt 级的 `clip_messages_by_chars`（从最老成对裁，保证 user/assistant 成对）。

## 常见误区

- **Redis 挂了就整体 500**：这份代码明确「Redis 不可用返回空结构」，记忆只是增强不是唯一依赖。
- **「摘要越滚越长」**：`MAX_SUMMARY_CHARS = 500` 把上界钉死，否则每次合一句会越滚越大。
- **把历史永远存内存**：进程重启就没了；落到 MySQL/Redis 才支持多实例。
- **WorkingMemory 永不清理**：有 TTL，也要在任务完成/切换话题时 `clear`，否则同一个会话的旧任务会污染新任务。

## 自测（带答案）

1. 三层记忆分别存在哪？
   答：短期 MySQL（会话消息）、工作 Redis、长期 数据库画像。
2. `WorkingMemory.get()` 在 Redis 不可用时返回什么？
   答：`{"raw": [], "summary": ""}`，不抛异常。
3. 滚动摘要的触发条件与上限？
   答：raw 内容超出字符预算时触发；摘要 ≤ `MAX_SUMMARY_CHARS = 500` 字符。
4. `MAX_HISTORY_CHARS = 8000` 限制的是什么？
   答：最终进入 Prompt 的短期历史字符预算。

## 面试题

1. **多轮对话的历史会无限增长，怎么控制？** 答：窗口裁剪 + 字符预算 + 滚动摘要（旧轮压成摘要）；三层分工。
2. **记忆系统怎么做到可降级？** 答：Redis 访问包 try/except 返回空结构；记忆缺失时退化为无记忆对话。
3. **为什么用户画像要异步更新？** 答：画像抽取要调模型，慢且非关键路径，异步不阻塞响应。
