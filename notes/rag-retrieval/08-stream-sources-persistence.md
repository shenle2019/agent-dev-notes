# 流式回答里的来源：sources 怎么生成、怎么落库、怎么回显

## 一句话说清

SSE 的 `done` 事件带着本轮命中的 `sources`（chunk_id、文件名、分数、原文）发给前端；数据库只存轻量的 `source_refs = [{chunk_id, score}]`，刷新或翻历史时再按 chunk_id 回查 chunk 原文补全。

## 要解决的问题

1. 带 RAG 的流式回答长什么样？
2. sources 和 source_refs 有什么区别？
3. 为什么落库不存 full sources？
4. 历史回显时 chunk 被删了怎么办？
5. 整个 stream_chat 的执行顺序是什么？

## 知识地图

```
stream_chat_service.stream_chat(...)
  1. SessionService.get_session_or_404
  2. 预写占位 ChatMessage（status=0, request_id=uuid）
  3. 个性化 prompt（agent_name+scene）
  4. RAG:
       if LongTermMemory.should_write(request_text, user_id) → 跳过
       elif should_retrieve(request_text) → search_similar_chunks(top_k=3)
             → format_retrieved_chunks → build_rag_system_prompt
  5. build_stream_chain_context(..., rag_context=retrieved_text)
  6. SSE:
       start  {type:"start", message_id}
       delta  {type:"delta", text}
       done   {type:"done", response_text, sources[]}
       error  {type:"error", message}
  7. 落库: response_text、reference_sources = [{"chunk_id","score"}, ...]
```

## 核心概念

| 名称 | 说明 |
| --- | --- |
| `sources`（SSE done） | 完整：chunk_id、resource_id、chunk_index、file_name、score（round 4）、text |
| `source_refs`（落库） | 精简：只有 `chunk_id` 与 `score` |
| `reference_sources` | `ChatMessage` 上的列，保存 source_refs |
| `_build_reference_sources` | 历史回显用：按 chunk_id 回查 chunk 原文与文件名 |
| `_sse_data` | `data: {json}\n\n` 帧格式 |

## 流程与对比

**为什么落库只存引用**：每个 chunk 的正文在 `knowledge_chunks` 里已经有了，落库存全文等于复制一份、还会让消息表变得很大；存 `chunk_id + score` 就能回查。代价：chunk 被删了历史来源就查不到（代码给了「该参考片段已被删除」的提示）。

**done 帧的 sources 结构（代码）**

```python
sources = [{
  "chunk_id": c.get("chunk_id"), "resource_id": c.get("resource_id"),
  "chunk_index": c.get("chunk_index"), "file_name": c.get("file_name", ""),
  "score": round(c.get("score", 0), 4), "text": c.get("text", ""),
} for c in retrieved_chunks]
```

**历史回显**：接口返回消息时，`_build_reference_sources(db, raw_sources)` 用 `chunk_id` join `KnowledgeChunk` 和 `Resource`，补出 `file_name`、`text`、`resource_type` 等字段；找不到给空 text 与提示。

## 常见误区

- **落库存完整 text**：重复存储、消息表膨胀；存 chunk_id+score 就够。
- **只存 score 不存 chunk_id**：回查不到原文。
- **把 sources 放在首帧**：要等流结束（done）才知完整命中。
- **chunk 被删后回显报错**：要判空并给「该参考片段已被删除」。
- **忘了 round(score, 4)**：浮点数落库/传输会带长尾巴。

## 自测（带答案）

1. `sources` 里有哪些字段？
   答：`chunk_id`、`resource_id`、`chunk_index`、`file_name`、`score`、`text`。
2. 落库的 `source_refs` 存了哪些字段？
   答：`chunk_id`、`score`（score 取 4 位小数）。
3. 历史消息的来源怎么补全？
   答：`_build_reference_sources` 用 chunk_id 回查 knowledge_chunks 与 resources。
4. SSE 有哪几种事件？
   答：`start`、`delta`、`done`、`error`。

## 面试题

1. **RAG 回答怎么带出引用？**
   答：检索结果在 done 事件里以 sources 数组返回（含文件名、分数、原文）；前端展示；数据库只存 chunk_id+score，回显时回查。
2. **为什么存引用不存全文？**
   答：避免冗余、方便原文更新；引用可追溯；也避免消息表过大。
3. **如果被引用的块后来被删了怎么办？**
   答：回显时按 chunk_id 查不到 → 返回空 text 并显示「该参考片段已被删除」，不报错。
