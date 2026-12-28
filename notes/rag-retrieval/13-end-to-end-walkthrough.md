# 全链路走一遍：从上传简历到带来源的回答

## 一句话说清

同一份资料，写侧走「上传 → 解析 → 切块 → 向量化 → 双库落盘」，读侧走「问题向量化 → 带过滤召回 → 阈值/截断 → 拼提示词 → 流式生成 → 来源回传」；两侧共用同一个向量模型与维度，靠 `user_id` 过滤保证只读自己的资料。

## 要解决的问题

1. 用户问「我简历里的项目经历有哪些？」，系统里依次发生了什么？
2. 写侧和读侧靠什么衔接（共享哪些常量）？
3. 回答后面那「参考了 N 个知识片段」从哪来、怎么一步步到前端？
4. 哪一步出问题，会表现成什么现象？

## 知识地图

```
写侧（上传时做一次）
上传字节 → 解析（pypdfium2 / docx / txt）→ 清洗去重 → 递归切块 500/50
        → text-embedding-v4（1024 维）→ Qdrant（uuid + vector + payload）
        → MySQL knowledge_chunks（原文 + vector_id）

读侧（每次提问）
request_text → should_retrieve → 问题向量化（text_type="query"）
        → Qdrant query_points（filter user_id，limit top_k=3）
        → MySQL fetch_chunks_by_vector_ids → score ≥ 0.4 → text ≤ 800
        → format_retrieved_chunks → build_rag_system_prompt（只加规则）
        → build_stream_chain_context（资料拼进 user）
        → LLM 流式 → SSE start / delta / done(sources) / error
        → 前端 MessageBubble「参考了 N 个知识片段」
        → 落库 reference_sources = [{chunk_id, score}]
```

## 核心概念

| 环节 | 谁来做 | 产物 | 代码位置 |
| --- | --- | --- | --- |
| 上传 | `POST /upload/file` | resource 记录 | `app/routes/upload_routes.py` |
| 解析 | `_parse_pdf / _parse_docx / _parse_txt` | 纯文本 | `app/rag/core.py` |
| 切块 | `_split_chunks` | 500 字一块、50 重叠 | `app/rag/core.py` |
| 向量化 | `_generate_embeddings` | 1024 维向量 | `app/rag/core.py` |
| 写入 Qdrant | `_upsert_chunks` | point（vector + payload） | `app/rag/core.py` |
| 写入 MySQL | `save_chunks` | `knowledge_chunks` 行 | `app/rag/chunk_store.py` |
| 检索 | `search_similar_chunks` | 候选 chunks + score | `app/rag/retriever.py` |
| 注入 | `format_retrieved_chunks` / `build_rag_system_prompt` | 【参考资料】 + 规则 | `app/agent/prompt_layer.py` |
| 流式与来源 | `stream_chat_service.stream_chat` | SSE done.sources | `app/services/stream_chat_service.py` |
| 展示 | `MessageBubble.vue` | 折叠来源面板 | `agent-frontend-project` |

## 流程与对比

**把一次问答拆成 12 步**

1. 上传：`RagService.ingest_from_bytes(...)` 把临时文件写盘，交给 `ingest_file` 入库。
2. 解析：PDF 用 pypdfium2 抽字；每页平均字符数低于 `_SCANNED_PDF_AVG_CHARS`（20）就按 150 DPI 渲染成图走 OCR。
3. 清洗去重：`_filter_and_dedupe_chunks` 去空白、丢掉短于 `MIN_CHUNK_LEN`（20）的块、内容哈希去重。
4. 切块：`_split_chunks` —— `CHUNK_SIZE=500`、`OVERLAP=50`，优先在标题/段落/句末切。
5. 向量化：`EMBEDDING_MODEL="text-embedding-v4"`、`EMBEDDING_DIM=1024`、`EMBED_BATCH_SIZE=10`。
6. 落库：Qdrant point id 用 `uuid4()`，payload 带 `user_id / doc_category / file_name / chunk_index`；MySQL 写 `KnowledgeChunk(vector_id=...)`。
7. 提问：进入 `stream_chat`，先看 `LongTermMemory.should_write(...)`（长期记忆写入优先，是就跳过 RAG）。
8. 判断：`should_retrieve(request_text)` 为真才检索（空输入、寒暄这类纯闲聊跳过）。
9. 召回：`search_similar_chunks(query, user_id, db, top_k=3)` —— 必须带 `user_id` 过滤，这是权限边界。
10. 清洗：`score < 0.4` 丢掉；`text` 超过 800 截断；再 `format_retrieved_chunks` 拼出【参考资料】。
11. 生成：`build_rag_system_prompt` 只把使用规则写进 system；资料经 `build_stream_chain_context` 拼进 user，system 里的 `{}` 转义成 `{{}}`。
12. 回传：SSE `delta` 只带文本，`done` 带 `response_text` 和 `sources`；前端把 sources 挂到消息上；同时数据库只存 `reference_sources`（chunk_id + score），历史回显时 `_build_reference_sources` 回查原文。

**一次示例（数值仅示意）**：问「我简历里的项目经历有哪些？」→ top_k=3 召回 → 阈值后剩 2 条 → 回答写完，done.sources 2 条 → 前端显示「参考了 2 个知识片段」，两条相关度 61% / 58%。

**哪一步坏了会怎样**

| 出错环节 | 现象 |
| --- | --- |
| OCR 没触发 | 扫描件解析出空/很少字，查不到 |
| 切块过大 / 过小 | 召回片段不完整或语义被切断 |
| 嵌入模型或维度不一致 | 检索不到或直接报错 |
| 漏了 user_id 过滤 | 可能读到别人的资料（越权） |
| 阈值过严 | 总是走「本次未检索到相关参考资料」兜底 |
| system 里 `{}` 没转义 | 模板报错，整轮回答失败 |
| sources 没回传 | 回答正常但没有来源 |

## 常见误区

- **以为模型「读完了整个知识库」**：它只看到这一轮检索出来的 top_k 个片段。
- **以为上传立刻可用**：要等 ingest 完成（当前上传接口是同步入库）。
- **以为问题向量可以用别的模型**：必须与写侧同模型同维度同集合。
- **以为 0.4 阈值是「相关」保证**：那只是最低门槛。
- **以为来源是模型写的**：来源是检索结果的元数据，由 done 帧与历史回查给出。

## 自测（带答案）

1. 写侧的五个动作是什么？
   答：解析 → 清洗去重 → 切块 → 向量化 → 写 Qdrant 与 MySQL。
2. 读侧的四步是什么？
   答：问题向量化 → 带 user_id 过滤的 Qdrant 召回 → 阈值/截断并拼资料 → 拼提示词 → 流式生成、回传来源。
3. 写读两侧必须一致的常量有哪些？
   答：`EMBEDDING_MODEL`、`EMBEDDING_DIM`、Qdrant 的集合名（`knowledge_chunks`）。
4. 用户发「你好」会检索吗？
   答：不会，`should_retrieve` 把它当成闲聊跳过了。
5. 一次检索怎么变成「参考了 N 个知识片段」？
   答：done.sources → `finish(fullText, sources)` 写进 `assistantMessage.sources` → `MessageBubble` 的 `displaySources` 计算属性渲染。

## 面试题

1. **请你完整讲一遍 RAG 的链路，从上传文件到用户看到回答。**
   答：按上面的 12 步讲，写侧讲清楚解析、切块、向量化、双库；读侧讲清楚问题向量化、带 user_id 过滤的召回、阈值过滤、截断、拼提示词、流式生成与来源回传。
2. **为什么向量库和 MySQL 都要存？靠什么关联？**
   答：Qdrant 只存向量、分数和少量 payload；原文存在 MySQL 的 `knowledge_chunks`。两边用 `vector_id`（Qdrant point id）关联，再用 `resource_id` 回到文件。重建向量只要重算向量，不用重新解析原文。
3. **这套 RAG 的「可信」体现在哪几层？**
   答：数据隔离（user_id 过滤）→ 相关性门槛（0.4 阈值）→ 规则约束（按资料作答、不编造、无资料要说不知道）→ 来源可追溯（文件名、相关度、原文，历史回显可回查）。
4. **如果回答和资料对不上，你怎么排查？**
   答：先看本轮有没有检索结果、score 多少（是不是阈值/召回的锅）；再看检索到的 chunk 本身是否正确（解析、切块的问题）；然后看 prompt 是否把资料放对位置、转义是否有误；最后才是模型与提示词调参。
