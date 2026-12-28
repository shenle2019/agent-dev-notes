# 知识库构建：从文档到可检索的向量

文档上传之后，要经过解析、清洗、切块、分类、向量化，最后写进 Qdrant 与 MySQL 两套存储，才算「可检索」。这个主题沿着一份真实的后端代码，把这条离线链路讲清楚。

## 篇目

| # | 篇 | 一句话 |
| --- | --- | --- |
| 01 | [为什么需要 RAG](01-why-rag.md) | 大模型的三个缺口，以及 RAG 的离线/在线两条链路 |
| 02 | [Embedding 与向量模型](02-embedding-and-models.md) | 语义相近、坐标相近；text_type 与模型一致 |
| 03 | [Qdrant 入门](03-qdrant-concepts.md) | 集合、点、向量与载荷，隔离全靠 filter |
| 04 | [距离算法与 HNSW](04-distance-and-index.md) | 余弦 vs 欧氏 vs 内积；近似最近邻 |
| 05 | [知识库的四层架构](05-rag-architecture.md) | MinIO、resources、knowledge_chunks、Qdrant 各管什么 |
| 06 | [文档解析与清洗](06-parse-clean.md) | PDF/DOCX/TXT；标题层级转 #；去重门槛 |
| 07 | [切块基础](07-chunking-basics.md) | 500 / 50、递归切分与分隔符优先级 |
| 08 | [进阶切块](08-chunking-advanced.md) | 父子块、命题化、按结构切、LLM 切分 |
| 09 | [文档分类](09-doc-category.md) | resume / study_material / general 怎么判 |
| 10 | [向量化与 Qdrant 写入](10-embed-and-upsert.md) | 批量 10 条、先删后插、payload 四字段 |
| 11 | [入库服务与双库写入](11-ingest-service-dual-store.md) | 事务边界、回滚、孤儿向量 |
| 12 | [上传接口与前端验收](12-upload-frontend-acceptance.md) | 一次成功的上传长什么样，验收清单 |
| 13 | [总结](13-summary.md) | 五条主干、常量速查、讲解 vs 代码 |

## 读法

- 01 → 02 → 03 → 04：先明白为什么、向量是什么、存哪里、怎么算距离。
- 05：把四层架构和 id 关系先看明白，后面都是细节。
- 06 → 07 → 08 → 09：解析 → 切块 → 分类，离线处理的三步。
- 10 → 11 → 12：向量化写入、事务边界、上传验收。
- 13：用总结把地图合上。

## 主线

```
文档 → 解析（pypdfium2 / python-docx / TXT）
    → 清洗、去重
    → 切块（递归 500/50）
    → 分类（resume / study_material / general）
    → Embedding（text-embedding-v4，1024 维，batch 10）
    → Qdrant upsert + MySQL knowledge_chunks
    → 可检索
```
