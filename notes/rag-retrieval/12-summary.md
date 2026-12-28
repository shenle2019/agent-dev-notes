# 总结：RAG 读侧一张图

## 一句话说清

用户问题 → `should_retrieve` 判断 → 问题向量化 → Qdrant 带 user_id 过滤的 top_k 检索 → 阈值过滤 → 回查 MySQL 原文 → 截断 → 拼进 user 消息 → LLM 流式回答 → SSE done 带 sources → 前端展示、库里只存 chunk_id + score。

## 要解决的问题

1. 把读侧压缩成一张流程。
2. 关键常量的速查。
3. 全章哪三个最值得背的面试点？
4. 读侧还可以怎么改进？

## 知识地图

```
用户提问（stream_chat）
   │ LongTermMemory.should_write? → 是：跳过 RAG
   │ should_retrieve? → 否：跳过
   ├─ _embed_query：text-embedding-v4, 1024, text_type="query"
   ├─ Qdrant query_points: filter user_id (+doc_category), limit top_k=3, with_payload
   ├─ 回查 MySQL: fetch_chunks_by_vector_ids
   ├─ 过滤：score < 0.4 丢；text > 800 截
   ├─ format_retrieved_chunks → build_rag_system_prompt（规则）
   ├─ build_stream_chain_context：rag_context + 【用户问题】+ 问题；system 转义 {}
   ├─ LLM stream → §start/delta/done(sources)/error
   ├─ 落库：response_text、reference_sources=[{chunk_id,score}]
   └─ 前端 MessageBubble：「参考了 N 个知识片段」+ 相关度% + 原文
```

## 核心概念

| 常量 / 函数 | 值 / 作用 |
| --- | --- |
| `SCORE_THRESHOLD` | 0.4 |
| `MAX_TEXT_LEN` | 800 |
| `top_k` | 3（默认） |
| `_SCANNED_PDF_AVG_CHARS` | 20 |
| `RENDER_DPI` / `RENDER_SCALE` | 150 / 150÷72 ≈ 2.083 |
| `_OCR_ACTION` | OCRNormal |
| `should_retrieve` | 轻量跳过，默认检索 |
| `format_retrieved_chunks` | 生成【参考资料】 |
| `build_rag_system_prompt` | 只加使用规则，不加资料 |
| `_build_reference_sources` | 用 chunk_id 回查历史来源 |

## 流程与对比

**三个最值得背的点**
1. **三层控制**：user_id 权限过滤 → 0.4 阈值 → top_k 数量，缺一不可。
2. **规则与资料分开**：规则进 system，资料进 user；system 的 `{}` 要转义；无资料有兜底句。
3. **来源可追溯**：done 带 sources（含原文），落库只存 chunk_id+score，回显时回查。

**还能改的地方**：检索结果去重、动态 top_k、阈值可配置、knowledge_docs 状态表 + 异步入库、异常时清孤儿向量、评测集与召回率监控。

## 常见误区

- **把「检索」当「一定检索」**：有 should_retrieve 跳过逻辑。
- **忘了 user_id**：越权。
- **以为 Qdrant 只给向量**：它还给 score 与 payload。
- **以为来源是前端自己造的**：后端 done 事件与历史回查给的。

## 自测（带答案）

1. 读侧全流程的 6 个关键数字/常量？
   答：top_k=3、阈值 0.4、截断 800、扫描阈值 20 字/页、渲染 DPI 150、维度 1024。
2. 历史来源怎么恢复？
   答：`_build_reference_sources` 按 chunk_id 回查 `knowledge_chunks` + `resources`。
3. 空检索结果时提示词怎么变？
   答：`build_rag_system_prompt` 追加「本次未检索到相关参考资料…」兜底；不会塞假资料。

## 面试题

1. **RAG 在线链路完整讲一遍。**
   答：见上面流程：should_retrieve → embed query → Qdrant 过滤检索 → 回查 → 阈值/截断 → 参考资料 + 规则 → 流式生成 → SSE done 带 sources → 前端展示。
2. **RAG 的「可信」体现在哪？**
   答：回答基于检索资料（规则约束不编造）、给出文件名与相关度、可展开原文；落库存引用可回查。
3. **如果让你优化这个系统，你先动哪里？**
   答：检索质量（评测集 + 去重 + top_k 动态 + 阈值调参）、异步入库与状态表、异常补偿；最后才是 prompt 微调。
