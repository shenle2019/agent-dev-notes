# 检索函数设计：search_similar_chunks 的五个决定

## 一句话说清

`search_similar_chunks(query, user_id, db, top_k=3, doc_category=None)` 把「问题 → 向量 → Qdrant 过滤检索 → 回查 MySQL → 过滤截断」封成一个函数，里面每一个参数都有理由。

## 要解决的问题

1. 检索函数的签名为什么是这几个参数？
2. 查询侧的 embedding 要传什么 text_type？
3. 为什么 user_id 不是可选项？
4. 为什么要 `with_payload=True`？
5. 数据隔离怎么验证？

## 知识地图

```
search_similar_chunks(query, user_id, db, top_k=3, doc_category=None)
  1. QdrantClient；集合不存在 → return []
  2. _embed_query(query)：TextEmbedding(model=EMBEDDING_MODEL, input=query,
                    dimension=EMBEDDING_DIM, text_type="query")
  3. Filter(must=[user_id 必须] + doc_category 可选)
  4. client.query_points(collection_name=..., query=query_vector,
                         query_filter=..., limit=top_k, with_payload=True)
  5. vector_ids → fetch_chunks_by_vector_ids(db, ...) → chunk_map
  6. score < 0.4 丢；text 超 800 截；组装 dict 返回
```

## 核心概念

| 设计决定 | 原因 |
| --- | --- |
| 复用 `EMBEDDING_MODEL` / `EMBEDDING_DIM` 常量 | 查询和入库必须是同一个模型、同一维度，不能各写各的 |
| `text_type="query"` | 百炼接口区分文档侧与查询侧，查询要用 query |
| `user_id` 是必填参数 | 数据隔离，必须过滤 |
| `db: Session` 传进来 | 检索后要回查 MySQL 原文 |
| `with_payload=True` | 取回 file_name、doc_category、chunk_index 等元数据 |

## 流程与对比

**检索函数的六步**
1. 建 `QdrantClient(host, port)`；**集合不存在直接返回 `[]`**（没上传过知识库不至于让聊天 404）。
2. 问题向量化 `_embed_query`（1024 维）。
3. 过滤条件：`must=[FieldCondition(key="user_id", match=MatchValue(value=user_id))]`，`doc_category` 有就再追加一条。
4. `query_points(..., limit=top_k, with_payload=True)` —— 新版 API，替代废弃的 `search`。
5. 用返回的 id 列表批量 `fetch_chunks_by_vector_ids` 回查原文（`in_`）。
6. 分数过滤、截断、组 dict。

**返回结构**

```python
{
  "chunk_id": chunk.id, "resource_id": chunk.resource_id,
  "chunk_index": chunk.chunk_index, "text": chunk.text,
  "text_preview": chunk.text[:200], "score": hit.score,
  "file_name": hit.payload.get("file_name", ""),
  "doc_category": hit.payload.get("doc_category", ""),
}
```

**故障隔离**：整个函数包在 `try/except` 里，异常时 `print` 后 `return []`，聊天继续走无资料兜底。

## 常见误区

- **查询侧用 `text_type="document"`**：两侧角色不对，相似度会偏。
- **忘了 user_id 过滤**：会捞到别人的资料。
- **直接拿历史消息拼问题**：代码就用当前 `request_text` 检索，问题短而含混时召回差。
- **以为检索抛异常会让聊天失败**：不会，异常被吞掉返回 `[]`。
- **忘了 `collection_exists` 检查**：空库时 query 抛错。

## 自测（带答案）

1. `search_similar_chunks` 的五个参数是什么？
   答：`query`、`user_id`、`db`、`top_k=3`、`doc_category=None`。
2. 查询 embedding 的 text_type 传什么？
   答：`"query"`。
3. 集合不存在时返回什么？
   答：空列表 `[]`。
4. 检索函数出错会怎样？
   答：except 里 print 错误并返回 `[]`，不中断聊天。

## 面试题

1. **RAG 检索函数怎么设计？**
   答：入参 query/user_id/db/top_k/doc_category；内部：向量化 → 带过滤的向量检索 → 回查原文 → 阈值过滤 → 截断 → 返回带分数字段的列表；异常降级返回空。
2. **为什么 embedding 要分 document 和 query？**
   答：百炼这类模型的接口做了角色区分；入库用 document、查询用 query 才能得到对齐的向量。
3. **数据隔离怎么做、怎么测？**
   答：所有检索/删除 filter 都必须带 user_id；测试时用两个用户的资料互查，确认 A 的问题搜不到 B 的块。
