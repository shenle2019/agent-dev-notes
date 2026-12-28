# RAG 检索增强：读侧检索、过滤与来源

知识库「存进去」之后，这一主题讲怎么「读出来」：问题向量化、带权限过滤的向量检索、阈值与截断、拼进提示词、流式回答并带出可追溯的来源。

## 篇目

| # | 篇 | 一句话 |
| --- | --- | --- |
| 01 | [读侧四步](01-read-side-overview.md) | 向量化 → 检索过滤 → 注入 → 流式回答 |
| 02 | [扫描版 PDF OCR 兜底](02-parse-and-ocr.md) | pypdfium2 渲染 + 火山 OCRNormal |
| 03 | [递归字符切分器](03-recursive-splitter.md) | 按优先级找断点，500 / 50 |
| 04 | [双库落块](04-dual-store-chunks.md) | Qdrant 只存向量，MySQL 存原文 |
| 05 | [检索函数设计](05-retriever-design.md) | search_similar_chunks 的五个决定 |
| 06 | [三层控制](06-filter-threshold-topk.md) | 阈值 0.4、top_k 3、截断 800 |
| 07 | [拼进提示词](07-prompt-injection-isolation.md) | 规则进 system、资料进 user、花括号转义 |
| 08 | [流式来源与落库](08-stream-sources-persistence.md) | SSE done 带 sources，库里只存 chunk_id+score |
| 09 | [前端溯源](09-frontend-source-ui.md) | 「参考了 N 个知识片段」与相关度百分比 |
| 10 | [要不要检索](10-should-retrieve-and-memory.md) | should_retrieve 的轻量跳过与记忆写入优先 |
| 11 | [讲解与代码的差异](11-code-vs-notes-gaps.md) | 以代码为准的差异清单 |
| 12 | [总结](12-summary.md) | 读侧一张图与三个必背点 |
| 13 | [全链路走一遍](13-end-to-end-walkthrough.md) | 从上传简历到带来源回答的 12 步 |
| 14 | [前端落地与验收](14-frontend-acceptance.md) | sources → 「参考了 N 个知识片段」与四类验收 |

## 读法

- 01：先看读侧全貌与两个缺口。
- 02 → 03 → 04：读侧补的三块（OCR、递归切分、双库落块）。
- 05 → 06 → 07：检索函数 → 三层控制 → 拼提示词。
- 08 → 09 → 10：来源怎么传、前端怎么显示、什么时候跳过检索。
- 11 → 12：代码差异与总结。
- 13 → 14：把整条链路串起来走一遍，再对前端和验收的场景清单。

## 主线

```
should_retrieve → embed query → Qdrant(user_id 过滤, top_k=3)
    → 回查 MySQL → score≥0.4 → text≤800 → 【参考资料】
    → build_rag_system_prompt → ChatPromptTemplate → LLM 流式
    → SSE done(sources) → 前端折叠展示；落库只存 chunk_id + score
```
