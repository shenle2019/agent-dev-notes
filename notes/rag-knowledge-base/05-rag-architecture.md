# 知识库的四层架构：MinIO、MySQL、Qdrant 各管什么

## 一句话说清

一份文档从上传到可检索要过四层：MinIO 存原始文件，MySQL resources 记资源元数据，MySQL knowledge_chunks 存切块原文，Qdrant 存向量；用 `resource_id` 和 `vector_id` 把四者串起来。

## 要解决的问题

1. 知识库由哪几层组成，每层各自存什么？
2. 原文为什么要存 MySQL，不放在 Qdrant 里就完事？
3. vector_id、chunk_id、resource_id 三个 id 是什么关系？
4. 讲解里提到的 `knowledge_docs` 表是干什么的，代码里有吗？
5. 上传一份文档，数据分别流经哪些表？

## 知识地图

```
             上传（文件）
               │
               ▼
  ┌───────────────────┐
  │ MinIO 对象存储     │  原始文件
  └─────────┬─────────┘
            ▼
  ┌───────────────────┐    resource_id
  │ MySQL resources    │  文件名、hash、user_id、doc_category、过期时间
  └─────────┬─────────┘
            │ 解析 → 切块 → embedding
            ├──────────────────────────┐
            ▼                          ▼
  ┌───────────────────┐      ┌────────────────────┐
  │ MySQL knowledge_chunks │  │ Qdrant knowledge_chunks │
  │ text、chunk_index、char_count │  │ vector + payload(user_id, doc_category, │
  │ vector_id（与向量 1:1）    │  │           file_name, chunk_index)      │
  └───────────────────┘      └────────────────────┘

检索时：问题向量 → Qdrant 找 vector_id → MySQL 回查 text → 拼进 Prompt
```

## 核心概念

| 层 | 存什么 | 关键字段 |
| --- | --- | --- |
| MinIO | 原始文件二进制 | storage_path / file_path、file_hash |
| resources | 文件元数据 | id、user_id、file_name、file_hash、doc_category、resource_type、storage_scene、expire_time |
| knowledge_chunks（MySQL） | 切块原文 | id、resource_id、chunk_index、text、char_count、vector_id（唯一） |
| Qdrant | 向量 + 少量 payload | id=vector_id、vector、payload |

- `resource_type`：0 文件、1 图片、2 音频；只有文件类型才走 RAG 入库。
- `storage_scene`：0 长过期 / 1 短过期 / 2 仅提取 / 3 永久。
- **`knowledge_docs` 是讲解提到的「文档状态表」**（file_id、status、chunk_count、error_msg），用于跟踪入库进度；**当前这份代码没有这张表**，只靠 resources + knowledge_chunks 同步写入。

## 流程与对比

**为什么原文要另存 MySQL**

| 放在 Qdrant payload | 存 MySQL knowledge_chunks |
| --- | --- |
| 全文一大坨，payload 膨胀 | 原文单独列，检索回查（`in_` 批量） |
| 改切块策略要重写所有点 | 可以只删 text 行 + 删向量重建 |
| 不好做事务/统计 | 可以 SQL 查、count、对账 |
| 但查询时还得回一次 | 多一次数据库往返，用 `fetch_chunks_by_vector_ids` 批量查回 |

**一次上传要写的顺序**

1. `UploadService.save_file` → MinIO 存文件 + `resources` 插入（`file_hash + user_id` 唯一，重复会命中去重）。
2. `RagService.ingest_from_bytes`：临时文件 → `ingest_file` → 向量 upsert 到 Qdrant。
3. `save_chunks`：旧的 `knowledge_chunks` 按 resource_id 删掉 → 插入新块（`vector_id` 与 Qdrant 的点 id 一致）。

## 常见误区

- **以为向量库能包办一切**：文本、元数据、事务仍靠 MySQL。
- **忘了 `vector_id` 一对一**：Qdrant 的点 id 必须等于 MySQL 的 `vector_id`，否则回查不到原文。
- **以为 `knowledge_docs` 在代码里存在**：图里画了表，但代码没有建；讲解是设计稿、代码是当前实现。
- **所有上传都进 RAG**：只有 `resource_type` 为文件的才会触发入库。
- **name 当主键**：文件按 `user_id + file_hash` 唯一，不按文件名。

## 自测（带答案）

1. 四层各存什么？
   答：MinIO 原始文件；resources 元数据；knowledge_chunks 切块原文；Qdrant 向量与 payload。
2. vector_id 的作用？
   答：它是 Qdrant 点的 id，同时存在 MySQL `knowledge_chunks.vector_id`，检索时用它把命中向量换回原文。
3. 为什么原文不塞在 Qdrant 的 payload 里？
   答：payload 适合少量可过滤的元数据；大文本塞进去会膨胀，且不便改切块重建与 SQL 统计。
4. 当前代码里没有哪张讲解提到的表？
   答：`knowledge_docs`。

## 面试题

1. **画一下 RAG 知识库的表结构。**
   答：resources（文件元数据，resource_id 主键）→ knowledge_chunks（chunk_id 主键，resource_id 外键，text、chunk_index、vector_id）→ Qdrant 点（id 即 vector_id）。MinIO 存文件，`resources.file_hash + user_id` 做去重。
2. **为什么叫「双库」架构，代价是什么？**
   答：Qdrant 管向量相似度，MySQL 管原文与关系数据。代价是两份数据要一致：可能 Qdrant 写了、MySQL 失败留下孤儿向量，需要 `knowledge_docs` 状态表或补偿/清理任务。
3. **怎么设计知识库的元数据？**
   答：文件级：owner（user_id）、文件名、hash、分类 doc_category、资源类型、过期时间；块级：chunk_index、原文、字符数、vector_id。
