# Qdrant 入门：集合、点、向量与载荷

## 一句话说清

Qdrant 是专门存向量的数据库：一个集合（Collection）规定了维度和距离算法，每条点（Point）由 id、向量和可过滤的载荷（payload）组成，用 upsert 写入、用 query_points 搜最近邻。

## 要解决的问题

1. MySQL 有索引，为什么不用它做向量检索？
2. Qdrant 里的集合、点、向量、载荷分别是什么？
3. 多用户的知识库，怎么保证 A 搜不到 B 的资料？
4. 写入和检索的代码长什么样？
5. 哪些字段该进 payload，哪些不该？

## 知识地图

```
Qdrant
 ├─ Collection: knowledge_chunks
 │    ├─ size = 1024        （向量维度）
 │    ├─ distance = COSINE  （距离算法）
 │    └─ points[]
 │         ├─ id       : uuid4 字符串
 │         ├─ vector   : [1024 个 float]
 │         └─ payload  : { user_id, doc_category, file_name, chunk_index }
 └─ 检索：query_points(query=问题向量, query_filter=Filter(must=[user_id 条件]), limit=top_k, with_payload=True)
```

## 核心概念

| 概念 | 说明 |
| --- | --- |
| Collection | 相当于一张表：固定向量维度与距离算法 |
| Point | 一条记录 = id + vector + payload |
| Payload | 附着在点上的 JSON 元数据，用来过滤与展示 |
| Payload Index | 给 payload 字段建索引，过滤才快；不建就退化为逐点扫 |
| Filter | `must` / `should` / `must_not`，按 payload 字段过滤 |
| HNSW | 近似最近邻图索引，Qdrant 对 vector 自动建 |
| upsert | 有则更新无则插入，按 id 幂等 |
| wait=True | 同步等待写入完成，便于立刻检索验 |

## 流程与对比

```python
# 建集合（core.py）
QdrantClient(host=settings.qdrant_host, port=settings.qdrant_port)
client.create_collection(
    collection_name="knowledge_chunks",
    vectors_config=VectorParams(size=EMBEDDING_DIM, distance=Distance.COSINE),
)

# 写入（_upsert_chunks）
client.delete(collection_name=..., points_selector=FilterSelector(filter=Filter(
    must=[FieldCondition(key="user_id", match=MatchValue(value=user_id)),
          FieldCondition(key="file_name", match=MatchValue(value=file_name))])))
client.upsert(collection_name=..., points=[
    PointStruct(id=vector_id, vector=vec,
                payload={"user_id": user_id, "doc_category": cat,
                         "file_name": name, "chunk_index": i})
], wait=True)

# 检索（retriever.py）
client.query_points(collection_name=..., query=query_vector,
    query_filter=Filter(must=[FieldCondition(key="user_id", match=MatchValue(value=user_id))]),
    limit=top_k, with_payload=True)
```

**隔离靠 filter，不是靠集合**：所有用户共用一个 Collection，每条点的 payload 带 `user_id`，每次检索都必须带 `user_id` 条件，否则越权。

## 常见误区

- **用 MySQL `LIKE` 做语义检索**：只能匹配字面，换个说法就找不到。
- **在 MySQL 里存向量、全表算余弦**：数据一多就是 O(N×1024) 的暴力扫描。
- **每个用户建一个 Collection**：运维成本爆炸，用户多了管理不过来。
- **检索忘记加 user_id 过滤**：直接看到别人的资料。
- **把几百字原文塞进 payload**：payload 适合少量元数据，正文放 MySQL 用 id 回查。
- **以为 set 了向量就会精确匹配**：HNSW 是近似的，不一定 100% 召回。

## 自测（带答案）

1. Qdrant 里一个集合必须固定哪两件事？
   答：向量维度（size）和距离算法（distance）。
2. 这段代码为什么先 delete 再 upsert？
   答：同一用户同一文件重新上传时先删掉旧的所有块，避免新旧向量混在一起。
3. payload 里存了哪四个字段？各自有什么用？
   答：`user_id` 隔离数据；`doc_category` 过滤文档类型；`file_name` 展示来源与删除定位；`chunk_index` 排序与定位。
4. 多用户隔离是靠什么实现的？
   答：靠每次检索/删除都带 `user_id` 的 FieldCondition 过滤。

## 面试题

1. **为什么向量检索不用 MySQL 做？**
   答：高维向量的相似度是遍历比较，MySQL 的 B+ 树索引帮不上；Qdrant 用 HNSW 图索引做近似最近邻，能在海量向量里毫秒级返回。
2. **Qdrant 的 payload 和向量是什么关系？**
   答：向量负责相似度检索，payload 是随点附带的元数据（这里是 user_id、doc_category、file_name、chunk_index），可过滤、可展示；两者在同一条 Point 上但职责不同。
3. **多租户知识库怎么做隔离？**
   答：单集合 + 每条点写 user_id + 所有查询/删除都强制带 user_id 的 Filter；需要时再按 doc_category 二次过滤；不采用每用户一个集合。
