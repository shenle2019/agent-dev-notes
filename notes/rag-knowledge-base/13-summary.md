# 总结：知识库构建的五条主干

## 一句话说清

从一份文件到可被检索的知识，要依次打通五条线：解析、切块、分类、向量化、双库写入；每条线各有一个最常见的坑。

## 要解决的问题

1. 把这一章压缩成一张图。
2. 5 条主干各自的核心是什么？
3. 全章出现过的常量有哪些？
4. 讲解与代码有哪些不一致？
5. 面试时最可能被问到什么？

## 知识地图

```
 ① 解析       PDF(pypdfium2/OCR) / DOCX(python-docx + 大纲级别→#) / TXT
      ↓        _normalize 清洗
 ② 切块       RecursiveCharacterTextSplitter  chunk_size=500  overlap=50
      ↓        标题→段落→换行→句子→逗号→字；<20 丢；MD5 去重
 ③ 分类       resume / study_material / general；显式优先 → 关键词计分
      ↓
 ④ 向量化     text-embedding-v4 · 1024 维 · batch 10 · text_type document
      ↓
 ⑤ 双库写入   Qdrant 先删(user_id+file_name)后 upsert；MySQL knowledge_chunks
                先删(resource_id)后 add_all + flush → commit
```

## 核心概念

| 主线 | 核心 | 最常见的坑 |
| --- | --- | --- |
| 解析 | pypdfium2、python-docx、`w:outlineLvl` | 扫描件没文字层、标题层级丢 |
| 切块 | 递归字符切分 500/50 | 硬切把句子切碎、忘去重 |
| 分类 | `infer_doc_category` | 显式被覆盖、改了分类不同步 payload |
| 向量化 | text-embedding-v4 / 1024 / 10 条一批 | 查询/入库 model 或 text_type 不一致 |
| 双库写入 | Qdrant + knowledge_chunks + vector_id 1:1 | Qdrant 成功 MySQL 失败留孤儿向量 |

**常量的速查（`app/rag/core.py` / `retriever.py`）**

| 常量 | 值 | 在哪 |
| --- | --- | --- |
| `EMBEDDING_MODEL` | `text-embedding-v4` | core.py |
| `EMBEDDING_DIM` | 1024 | core.py |
| `EMBED_BATCH_SIZE` | 10 | core.py |
| `COLLECTION_KNOWLEDGE` | `knowledge_chunks` | core.py |
| `CHUNK_SIZE` / `OVERLAP` | 500 / 50 | core.py |
| `MIN_CHUNK_LEN` | 20 | core.py |
| `_SCANNED_PDF_AVG_CHARS` | 20 | core.py |
| `SCORE_THRESHOLD` | 0.4 | retriever.py |
| `MAX_TEXT_LEN` | 800 | retriever.py |

## 流程与对比

**讲解 vs 代码：以代码为准的几处**

| 讲解说法 | 代码实际 |
| --- | --- |
| 向量模型 text-embedding-v3 | `text-embedding-v4` |
| PDF 用 PyPDF2 | `pypdfium2` |
| 有 `knowledge_docs` 状态表 | 没有这张表，只有 `knowledge_chunks` |
| 上传入库可用 BackgroundTasks 异步 | 上传路由同步调用 `ingest_from_bytes` |
| 切块示例 1000/150 | 常量 500/50 |

（读侧主题里还有「读侧」的差异：阈值、top_k、去重等。）

## 常见误区

- **只背概念不看代码**：常量和字段名一开口就露馅。
- **把讲解当最终事实**：讲解是设计讲解，代码才是这次落地的版本。
- **以为一次上传就永久有效**：过期资源会被清理任务回收。
- **以为所有文档一样切**：结构不同、策略不同。

## 自测（带答案）

1. 背出「解析 → 入库」五条主干。
   答：解析（pypdfium2/python-docx/TXT 清洗）→ 切块（递归 500/50）→ 分类（resume/study_material/general）→ 向量化（text-embedding-v4 1024 维 batch 10）→ 双库写入（Qdrant + knowledge_chunks）。
2. 你全章觉得最容易出错的是哪一步？
   答：切块与模型一致性——切块影响召回质量，模型/维度/text_type 不一致会让整个索引白建。

## 面试题

1. **从零讲一遍知识库构建的流程。**
   答：见上面五条主干；每步说出输入输出与关键常量。
2. **知识库效果不好，你会从哪查？**
   答：先看解析是否干净、切块是否合理（块大小、边界）、分类是否对、向量模型/维度是否一致、检索阈值与 top_k、最后才是 prompt。
3. **哪些地方有改进空间？**
   答：加 `knowledge_docs` 状态表跟踪入库、把 ingest 放后台异步、异常时补删除孤儿向量的补偿、加检索评测集。
