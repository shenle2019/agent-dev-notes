# 双库落块：Qdrant 只存向量，MySQL 存原文

## 一句话说清

向量入库时，Qdrant 只保存 `vector_id`、向量和四个 payload 字段，切块原文存进 MySQL 的 `knowledge_chunks`，两边用 `vector_id` 一一对应；检索先查 Qdrant 拿 id 和 score，再按 id 回 MySQL 取原文。

## 要解决的问题

1. 为什么 Qdrant 不存原文，非要放 MySQL？
2. 两张表/两套存储靠什么关联？
3. 写入的顺序是什么，为什么要这样排？
4. 一块一 id 还是多块一 id？
5. 重建索引要删哪些东西？

## 知识地图

```
               ┌──────────── 切块（500 字）
               ▼
   embedding → Qdrant 点                  MySQL knowledge_chunks
   id = uuid4  ────────── vector_id ─────   vector_id（唯一）
   vector(1024)                            text（原文）
   payload: user_id, doc_category,         chunk_index, char_count
            file_name, chunk_index          resource_id → resources.id

   检索：Qdrant 命中 → hit.id → fetch_chunks_by_vector_ids → text
```

## 核心概念

| 字段 | 表 | 作用 |
| --- | --- | --- |
| `vector_id` | knowledge_chunks | 与 Qdrant 点 id 相同，唯一键 |
| `chunk_index` | knowledge_chunks | 块在同文件内的顺序（0 起） |
| `text` | knowledge_chunks | 切块原文（MEDIUMTEXT） |
| `char_count` | knowledge_chunks | len(text) |
| `resource_id` | knowledge_chunks | 外键→resources.id，归属文件 |
| `file_name` | Qdrant payload | 展示来源文件名，删除时定位 |
| `user_id` / `doc_category` | Qdrant payload | 检索过滤条件 |

## 流程与对比

**写入顺序**（讲解与代码一致）：
1. 新块 `uuid4()` 为 id，upsert 进 Qdrant（先删同 user+file 旧点）；
2. `save_chunks`：`delete where resource_id` → `add_all(KnowledgeChunk(...))` → `db.flush()` → 外层 `commit()`。

**为什么要这样分**：向量库存向量擅长「相似度」；原文放 MySQL 可以事务、统计、重建（改切块策略或换模型时，只删向量与 chunk 行重跑），也避免把大文本塞进 payload。代价是多一次查询（`fetch_chunks_by_vector_ids` 用 `in_` 一次查回）。

**重建索引**：删 Qdrant 里该文件的点（按 user_id+file_name）+ 删 MySQL 里该 resource 的 chunk 行 → 重新 ingest。

## 常见误区

- **往 Qdrant payload 里塞原文**：payload 只放小元数据。
- **两个 id 对不上**：vector_id 与 Qdrant 点 id 不是同一个值 → 回查不到。
- **先写 MySQL 再写 Qdrant**：Qdrant 失败留下「有原文搜不到」；讲解与代码都是先写 Qdrant。
- **重建时只删 Qdrant**：MySQL 的旧 chunk 还在，会重复。
- **以为有事务跨库**：两套存储没有共同事务，可能留孤儿向量。

## 自测（带答案）

1. `vector_id` 存在哪两处，怎么对应？
   答：Qdrant 点的 id 和 MySQL `knowledge_chunks.vector_id`，值相同。
2. `save_chunks` 的两步？
   答：先按 `resource_id` delete 旧行，再 add_all 新块并 flush。
3. 为什么要「先删旧再写新」？
   答：同一文件重传/重建时清掉旧块，避免新旧混存。
4. 检索时回查原文做什么？
   答：Qdrant 命中只给 id 和 score，拿 `fetch_chunks_by_vector_ids` 从 MySQL 取 text 与序号。

## 面试题

1. **向量库和关系库怎么配合？**
   答：向量库存向量与少量 payload 做相似度检索；关系库存原文和关联数据；用唯一的 vector_id 关联；检索先查向量再批量回查原文。
2. **为什么不用 Qdrant 的 payload 存全文？**
   答：payload 适合过滤用的小字段；全文大且要更新、事务、统计，放 MySQL 更合适。
3. **两套存储怎么保持一致？**
   答：写入定序 + 状态表/重试；失败后按 resource 重跑；定期对账（vector_id 是否存在、数量是否一致）。
