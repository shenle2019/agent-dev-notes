# 向量化与 Qdrant 写入：批量 10 条、先删后插、payload 四字段

## 一句话说清

切好的块按 10 条一批调 embedding 接口，拿到 1024 维向量后，用 `uuid4` 给每块生成 id，把它和向量、四个 payload 字段用 upsert 写进 Qdrant；写之前先按用户 + 文件名删掉旧点，保证重传幂等。

## 要解决的问题

1. embedding 接口怎么批量调，怎么对齐返回？
2. Qdrant 写入时的 id 从哪来、为什么用 uuid4？
3. 同名文件重传，旧向量去哪了？
4. payload 里放哪四个字段，为什么？
5. 写入失败会怎样？

## 知识地图

```
chunks（list[str]）
   │ _generate_embeddings
   │   for i in range(0, len(texts), EMBED_BATCH_SIZE=10):
   │       TextEmbedding.call(model=EMBEDDING_MODEL, input=batch,
   │                        dimension=1024, text_type="document")
   │       按 text_index 排序 → 收集
   ▼
vectors（list[list[float]]，与 chunks 一一对应）
   │ _upsert_chunks(chunks, vectors, user_id, doc_category, file_name)
   │   1. len 校验（两边必须一样长）
   │   2. ensure_collection（没有就建）
   │   3. delete(user_id + file_name 过滤) ← 先删旧
   │   4. 每个 chunk → uuid4 → PointStruct(id, vector, payload)
   │   5. upsert(..., wait=True)
   ▼
return vector_ids（交给 MySQL knowledge_chunks 存）
```

## 核心概念

| 名称 | 值 / 说明 |
| --- | --- |
| `EMBEDDING_MODEL` | `"text-embedding-v4"` |
| `EMBEDDING_DIM` | 1024 |
| `EMBED_BATCH_SIZE` | 10 |
| `COLLECTION_KNOWLEDGE` | `"knowledge_chunks"` |
| 点的 id | `str(uuid.uuid4())`，回传作 MySQL 的 `vector_id` |
| payload | `user_id`、`doc_category`、`file_name`、`chunk_index` 四个字段 |

## 流程与对比

**为什么先删后插**：同一用户把同名文件改了一版再传，如果只 upsert 新点，旧版本的块还留在集合里，会搜出来过时内容；按 `user_id + file_name` 删一次可以保证这份文件的向量只有最新版。删旧是「该用户该文件」的 filter，不影响别人。

**为什么 id 用 uuid4**：不能按序号，因为多文件/多用户会撞；用内容 hash 又会在内容变化时无法覆盖旧 id；uuid4 全局唯一，同时作为 MySQL `vector_id` 的主键值。

**payload 每个字段的用途**：
- `user_id` → 数据隔离的过滤字段；
- `doc_category` → 按类型过滤；
- `file_name` → 前端展示来源文件名、删除时定位；
- `chunk_index` → 排序与去重。

**对齐**：`_generate_embeddings` 里每个 batch 的返回按 `text_index` 排序后 append，才能和 `chunks` 顺序一致；`_upsert_chunks` 开头还检查 `len(chunks) == len(vectors)`。

## 常见误区

- **不改 `len` 校验**：少一个向量就对错 chunk，检索出来是错的文本。
- **用自增 id 当点 id**：不同批次会冲突覆盖。
- **不先删旧点**：重传后新旧混存，检索到已删除的旧内容。
- **payload 里没有 user_id**：检索无法做隔离。
- **忘 `wait=True`**：写完立刻搜可能搜不到（写入未完成）。
- **payload 塞原文**：原文应放 MySQL。

## 自测（带答案）

1. 代码里 embedding 的 batch 大小、模型、维度？
   答：10 条一批，`text-embedding-v4`，1024 维。
2. 为什么要按 `text_index` 排序返回结果？
   答：让向量和 chunk 的输入顺序一一对应。
3. 重传同一文件时旧向量怎么处理？
   答：`_upsert_chunks` 先按 `user_id + file_name` 过滤 delete 旧点，再 upsert 新点。
4. 点 id 和 MySQL 哪个字段对应？
   答：`knowledge_chunks.vector_id`，值相同（uuid4）。

## 面试题

1. **向量入库的流程说一下。**
   答：文档 → 切块 → 批量 embedding → 生成 uuid 作点 id → 建 payload（user_id、doc_category、file_name、chunk_index）→ 先删旧点再 upsert → 把 vector_id 写回 MySQL。
2. **重复上传同一个文件怎么保证幂等？**
   答：先按 user_id + file_name 删掉旧向量（或旧 chunk 行），再写新的；MySQL 侧同样先 delete 后 add_all。
3. **为什么 payload 只放元数据，不放原文？**
   答：payload 是给过滤和展示用的小字段；正文在 MySQL 可事务、可更新、可重建，检索拿 id 回查即可。
