# 读侧四步：问题向量化、检索过滤、注入、流式回答

## 一句话说清

上一章把知识「存进去」，这一章讲怎么「读出来」：用户的问题先向量化，去 Qdrant 找回最相近的块，经过阈值与数量过滤，再拼进提示词交给模型，最后连来源一起流式返回。

## 要解决的问题

1. 一次带知识库的问答，从用户输入到答案回来要经过哪几步？
2. 「三层控制」分别控制什么？
3. 为什么检索结果还要过滤，不能直接给模型？
4. 读侧要解决哪两个「上一章留下的缺口」？
5. 「可信度」靠什么保证？

## 知识地图

```
用户提问
  │
  ├─ 1. 判断要不要检索（should_retrieve）
  ├─ 2. 问题向量化（text_type="query"，同一个 1024 维模型）
  ├─ 3. Qdrant 检索：user_id 过滤 + top_k + 相似度分数
  ├─ 4. 三层控制：权限（user_id）→ 阈值（≥0.4）→ 数量（top_k=3）
  │        └─ 命中的 vector_id 回查 MySQL 拿原文
  ├─ 5. 拼装：format_retrieved_chunks → build_rag_system_prompt → 注入 user 消息前
  └─ 6. 流式生成：SSE start / delta / done(带 sources) → 落库只存 chunk_id + score
```

## 核心概念

| 概念 | 说明 |
| --- | --- |
| 读侧四步 | 向量化 → 检索过滤 → 注入 → 流式生成 |
| 三层控制 | 权限过滤（user_id）、相似度阈值、召回数量 top_k |
| 回查 | Qdrant 只给 vector_id 与 score，原文要回 MySQL `knowledge_chunks` 取 |
| 来源（sources） | 每个命中块的 chunk_id、file_name、score、text |
| 兜底 | 检索不到时，提示词让模型「不确定就明说」 |
| 跳过检索 | 寒暄、确认、极短输入不检索，省调用、降噪声 |

## 流程与对比

**上一章留下的两个缺口（讲解 13.1 提出）**

| 缺口 | 本次怎么补 |
| --- | --- |
| 扫描版 PDF 没有文字层 | `pypdfium2` 渲染成图 + 火山 OCR 兜底（13.2） |
| 长文档一整块、多层级结构 | 递归字符切分器按标题逐级切（13.3） |

**离线 ↔ 在线 的对应关系**

```
离线：文档 → 切块 → embedding(document) → Qdrant + MySQL
在线：问题 → embedding(query)  → Qdrant 检索 → MySQL 回查 → Prompt → LLM
        ▲ 必须同一个模型、同一个维度、同一个 Collection
```

## 常见误区

- **以为检索到就直接塞进提示词**：不过阈值、不截断，噪声比信息还多。
- **忘了权限过滤**：没有 `user_id` 过滤就会跨用户检索。
- **在 Qdrant 里找原文**：Qdrant 只存向量和元数据，原文在 MySQL。
- **以为检索失败要让请求报错**：代码里检索异常是 `print` 后返回 `[]`，聊天照常走「无资料」路径。

## 自测（带答案）

1. 读侧的四步是什么？
   答：问题向量化 → 向量检索 + 三层控制 → 拼装注入 → 流式生成。
2. 三层控制分别控制什么？
   答：权限（user_id 过滤）、阈值（score ≥ 0.4）、数量（top_k）。
3. 检索失败时系统怎么表现？
   答：`search_similar_chunks` 捕获异常打印后返回空列表，聊天继续走兜底提示词。
4. 为什么要单独判断「是否检索」？
   答：寒暄、确认语等不检索，省一次 embedding 调用，也避免无关块污染上下文。

## 面试题

1. **讲一下 RAG 的在线读取流程。**
   答：判断是否检索 → 问题向量化（query）→ Qdrant 带 user_id 过滤的 top_k 检索 → 分数阈值过滤 → vector_id 回查 MySQL 原文 → 截断 → 拼【参考资料】→ system prompt 追加使用规则 → 流式生成 → SSE done 带 sources。
2. **RAG 的检索结果怎么变成模型输入？**
   答：`format_retrieved_chunks` 拼成带文件名的【参考资料】，`build_rag_system_prompt` 只追加「如何使用资料」的规则，资料本身拼在 user 消息之前，system 提示里花括号要转义。
3. **怎么让 RAG 回答可追溯？**
   答：检索结果保留 chunk_id、文件名、分数，随 SSE done 的 sources 返回，前端展开显示；落库只存 chunk_id+score，刷新后按 chunk_id 回查原文。
