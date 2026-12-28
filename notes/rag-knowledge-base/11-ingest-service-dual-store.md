# 入库服务与双库写入：事务边界在哪、失败了怎么办

## 一句话说清

`RagService.ingest_from_bytes` 把「写向量（Qdrant）+ 写原文（MySQL）」串成一次入库：先写临时文件、解析切块、embedding、upsert Qdrant，再 `save_chunks` 写 MySQL 并 commit；失败时 MySQL 能 rollback，但 Qdrant 已写入的向量不会回滚。

## 要解决的问题

1. 一次上传的入库服务做了哪些步骤？
2. `save_chunks` 具体怎么写、为什么先删？
3. 事务边界在哪？两边不一致怎么办？
4. 为什么用临时文件？用完会删吗？
5. 入库是同步还是异步？

## 知识地图

```
RagService.ingest_from_bytes(db, file_bytes, file_name, user_id, resource_id, doc_category)
  │
  ├─ 1. NamedTemporaryFile(suffix=后缀, delete=False) 写入临时文件
  ├─ 2. ingest_file(path, user_id, doc_category, original_file_name=file_name)
  │        _extract_text → infer_doc_category → _split_chunks
  │        → _generate_embeddings → _upsert_chunks（写 Qdrant）
  │        → IngestResult(chunks, vector_ids, ...)
  ├─ 3. save_chunks(db, resource_id, chunks, vector_ids)
  │        len 校验 → delete where resource_id → add_all(KnowledgeChunk…) → db.flush()
  ├─ 4. db.commit()
  ├─ except: db.rollback(); raise
  └─ finally: unlink 临时文件
```

## 核心概念

| 名称 | 说明 |
| --- | --- |
| `RagService.ingest_from_bytes` | 入库服务入口：从字节流到双库 |
| `save_chunks` | 写 MySQL `knowledge_chunks`：先删旧行再批量插 |
| `db.flush()` | 把 SQL 发出去但不 commit；由外层 commit |
| `db.rollback()` | 失败时回滚 MySQL 事务 |
| 孤儿向量 | Qdrant 写成功、MySQL 失败后残留的向量点 |
| 临时文件 | 调 `ingest_file` 需要文件路径，用 `NamedTemporaryFile` 中转 |

## 流程与对比

**`save_chunks` 的写法**

```python
def save_chunks(db, resource_id, chunks, vector_ids):
    if len(chunks) != len(vector_ids): raise ...
    db.query(KnowledgeChunk).filter(KnowledgeChunk.resource_id == resource_id)\
      .delete(synchronize_session=False)         # 先删旧块
    db.add_all([
        KnowledgeChunk(resource_id=resource_id, chunk_index=i,
                       text=t, char_count=len(t), vector_id=vid)
        for i, (t, vid) in enumerate(zip(chunks, vector_ids))
    ])
    db.flush()   # 不 commit
```

**事务边界**：Qdrant 不是关系数据库，没有和 MySQL 共享事务。顺序是「先 Qdrant、后 MySQL」：
- 若 Qdrant 成功、MySQL 失败 → 向量留下、原文没有 → 检索能命中但回查不到 text（所以 `fetch_chunks_by_vector_ids` 对找不到的 id 要跳过）。
- 若先 MySQL 成功、Qdrant 失败 → 原文在但搜不到。
- 讲解建议用 `knowledge_docs` 状态表记录 status / chunk_count / error_msg，失败重试；当前代码没有这张表。

**重复上传**：`save_chunks` 先删 `where resource_id`；Qdrant 也先按 `user_id + file_name` 删；两边都是「覆盖式」写法。

## 常见误区

- **以为 `db.rollback()` 也能回滚 Qdrant**：不能，Qdrant 写入已经生效。
- **`save_chunks` 里自己 commit**：会打断上层事务，应只 flush。
- **忘了删临时文件**：finally 里必须 unlink。
- **上传路由同时出错**：接口是同步调用 `ingest_from_bytes`，长文档会卡请求（讲解提的是 BackgroundTasks 异步）。
- **上传即成功就以为入库成功**：要检查 `knowledge_chunks` 与 Qdrant 都有数据。

## 自测（带答案）

1. `ingest_from_bytes` 失败时，MySQL 回滚了吗？Qdrant 呢？
   答：MySQL 会 rollback；Qdrant 已写入的向量不能回滚，可能残留孤儿向量。
2. `save_chunks` 为什么先 delete 再 add？
   答：同一 resource 重新入库时清掉旧块，避免重复。
3. 临时文件、`flush` 与 `commit` 分别在哪一层？
   答：临时文件用 finally unlink；save_chunks 只 flush；commit 在 ingest_from_bytes 外层统一做。
4. 怎么发现「一次上传只写了向量没写原文」？
   答：看 MySQL `knowledge_chunks` 有无该 resource 的行；检索时回查不到 text。

## 面试题

1. **RAG 入库存两套数据，怎么保证一致？**
   答：尽量单事务处理关系库；非关系库按「先写向量后写原文」定序，失败靠状态表/重试/重跑补偿；或先写 MySQL 再从它重建向量。
2. **上传入库为什么要临时文件？**
   答：解析函数需要文件路径（pypdfium2 / python-docx 读文件），内存里的字节流先落一次盘，用完在 finally 删掉。
3. **长文档入库慢，怎么改？**
   答：把 ingest 放到后台任务（BackgroundTasks / 消息队列），接口立刻返回，用状态表跟踪进度；前端轮询或推送。
