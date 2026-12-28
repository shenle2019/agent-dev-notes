# -*- coding: utf-8 -*-
"""生成 notes/rag-knowledge-base 的 12 篇正文 + README（知识库构建：解析、切块、向量入库）。"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "notes" / "rag-knowledge-base"
OUT.mkdir(parents=True, exist_ok=True)

NOTES = {}

NOTES["01-why-rag.md"] = """# 为什么需要 RAG：大模型的三个缺口

## 一句话说清

大模型只有训练时见过的通用知识，答不了你的私有资料、不知道最新信息、答错了也不负责；RAG 先把资料做成可检索的索引，回答前把最相关的片段塞进提示词，让模型「开卷答题」并能指出出处。

## 要解决的问题

1. 模型为什么答不了公司内部的知识？「知识截止」指的是什么？
2. 模型一本正经地胡说（幻觉），换更大的模型能解决吗？
3. 微调和 RAG 都能往模型里灌知识，什么时候选哪个？
4. RAG 分几步？离线做什么、在线做什么？
5. 「可检索、可追溯、可复现」三个词分别落在链路的哪一段？

## 知识地图

```
用户提问
  ├─ 离线索引（一次性）
  │    上传文档 → 解析清洗 → 切块 → Embedding → 写向量库（Qdrant）
  │                                     └→ 原文存 MySQL（knowledge_chunks）
  └─ 在线检索（每次问答）
       问题 → Embedding → 向量检索 top_k → 阈值过滤 → 拼进 Prompt → LLM 流式回答
                                                          └→ 附来源（文件名 + 相关度）
```

## 核心概念

| 概念 | 说明 |
| --- | --- |
| RAG（Retrieval-Augmented Generation） | 先检索、再生成：把检索到的资料当上下文交给模型 |
| 幻觉 | 模型在没有依据时仍输出看似合理的答案 |
| 知识截止 | 模型的参数知识停在训练数据的时间点 |
| Embedding | 把文本映射成一个定长向量，语义相近的文本向量也相近 |
| Chunk（片段） | 文档被切成的检索最小单位 |
| top_k | 每次检索召回多少个片段 |
| 来源引用 | 回答下面列出参考的片段文件名与相似度，供人核对 |

## 流程与对比

**RAG 与微调**

| 维度 | RAG | 微调 |
| --- | --- | --- |
| 知识更新 | 改文档、重建索引即可 | 重新训练 |
| 成本 | 低（只花 embedding 与向量库） | 高（GPU、数据、标注） |
| 可溯源 | 天然带出处 | 不能 |
| 适合 | 频繁变化的事实型知识 | 固定的风格、格式、任务能力 |

**RAG 与长上下文**：把资料全塞进上下文，窗口有限、贵、注意力被稀释；RAG 只挑最相关的几块。

## 常见误区

- **以为接了向量库就是 RAG**：RAG 是「检索 + 生成」一条链路，向量库只是其中一环。
- **把 Embedding 当成加密**：它是有损压缩，不能拿向量还原原文。
- **只做在线不做离线**：没有解析、切块、入库，在线就无从检索。
- **检索出来就直接信**：还要做阈值过滤、截断、去重，并让模型「以资料为准」。

## 自测（带答案）

1. RAG 的两个阶段分别做什么？
   答：离线索引（解析 → 切块 → 向量化 → 入库），在线检索（问题向量化 → 召回 → 过滤 → 拼 Prompt → 生成）。
2. 为什么 RAG 能减少幻觉？
   答：回答前先给模型确凿的资料作依据，并在提示词里要求没有依据就明说；来源还能被人工核对。
3. 知识天天变，选微调还是 RAG？
   答：RAG——改文档重建索引即可，不用重训模型。
4. 「可追溯」在系统里靠什么实现？
   答：每个片段带 vector_id / chunk_id 与文件名，检索结果作为来源随回答一起返回并展示。

## 面试题

1. **讲一下 RAG 的完整链路。**
   答：离线：文档解析 → 清洗 → 切块 → embedding → 写入向量库并保存原文；在线：问题 embedding → 向量检索 top_k → 阈值过滤 → 拼成【参考资料】注入 Prompt → LLM 流式生成 → 返回答案与来源。
2. **RAG 和微调怎么选？**
   答：知识频繁变化、需要溯源选 RAG；要改变输出风格、格式、领域任务能力选微调；两者可以叠加。
3. **RAG 一定能消除幻觉吗？**
   答：不能。检索可能没命中，模型也可能不按资料回答。要靠阈值过滤 + 提示词约束 + 展示来源 + 没资料时的兜底话术。
"""

NOTES["02-embedding-and-models.md"] = """# Embedding 与向量模型：语义相近，坐标相近

## 一句话说清

Embedding 把一段文本映射成一个定长数字向量（这里 1024 维），语义越接近的两个文本，向量在空间里越接近——于是「找相似的资料」就变成了「算向量距离」。

## 要解决的问题

1. 为什么不用关键词匹配，非要用向量？
2. 同一个意思换种说法（「怎么退款」/「钱怎么退」），向量还能找到吗？
3. 市面上有哪几类 embedding 模型，怎么选？
4. 调用 embedding 接口有哪些坑（模型、维度、batch、text_type）？
5. 为什么入库和查询必须用同一个模型？

## 知识地图

```
文本 ──Embedding 模型──► [0.12, -0.03, ...]  1024 维
                                │
            ┌───────────────────┴───────────────────┐
        入库（文档块）                            查询（用户问题）
    text_type="document"                      text_type="query"
            └──────────── 同一个模型、同一个维度 ────────────┘
```

## 核心概念

| 概念 | 说明 |
| --- | --- |
| Embedding（向量化） | 把文本映射为定长浮点数组 |
| 维度 | 向量长度；代码常量 `EMBEDDING_DIM = 1024` |
| 语义相似 | 向量空间里距离近 ≈ 意思接近 |
| `text_type` | 阿里百炼接口区分文档侧（document）和查询侧（query） |
| batch | 一次接口调用可以送多条文本，代码里 `EMBED_BATCH_SIZE = 10` |

**四类模型对比（选型视角）**

| 模型 | 出处/类型 | 部署 | 特点 |
| --- | --- | --- | --- |
| OpenAI text-embedding-v3-small | OpenAI 云端 | API | 通用，贵，国内访问不便 |
| bge-m3 | BAAI 开源 | 自己部署，吃 GPU | 多语言，1024 维 |
| bce-embedding-base_v1 | 网易有道 | 开源/可部署 | 中文检索强 |
| 阿里云百炼 text-embedding-v3 | 阿里云 | API | 中文优化、便宜，入门首选 |
| 阿里云百炼 text-embedding-v4 | 阿里云 | API | **代码里实际用的模型** |

## 流程与对比

真实入库代码（`app/rag/core.py`）里的调用：

```python
resp = TextEmbedding.call(
    model=EMBEDDING_MODEL,            # "text-embedding-v4"
    input=batch,                      # 最多 EMBED_BATCH_SIZE=10 条
    dimension=EMBEDDING_DIM,          # 1024
    text_type="document",
)
if resp.status_code != HTTPStatus.OK:
    raise RuntimeError(...)
# 返回的 items 按 text_index 排序后才能和输入一一对应
```

**三个必须一致**：入库和查询用同一个 `EMBEDDING_MODEL`；向量维度与 Qdrant Collection 的 `size` 一致（1024）；查询侧必须传 `text_type="query"`。

## 常见误区

- **入库用 v4、查询用 v3**：两条不同空间的向量，距离没有意义。
- **维度改一半**：换了 1024→768 的模型，Collection 还是 1024，写入直接报错。
- **忘了查 `status_code`**：接口失败返回空，后面写入炸在莫名其妙的地方。
- **一次送几百条**：百炼有批量上限（代码按 10 条切批）。
- **乱序对应**：返回顺序不一定是输入顺序，要按 `text_index` 排序。
- **以为 embedding 越长越好**：块太长，语义被稀释、还可能超出模型 token 上限。

## 自测（带答案）

1. 代码里 embedding 模型、维度、批大小分别是多少？
   答：`text-embedding-v4`、`1024`、`EMBED_BATCH_SIZE = 10`。
2. `text_type` 在入库和查询时分别传什么？
   答：入库 `"document"`，查询 `"query"`。
3. 为什么一定要按 `text_index` 排序？
   答：接口返回的 items 顺序不保证与输入一致，不排序会把 A 的向量配给 B 的文本。
4. 为什么说换 embedding 模型等于重建索引？
   答：向量空间变了，旧向量在新模型下不再有语义，必须整库重算。

## 面试题

1. **Embedding 是什么？为什么能表示语义？**
   答：把文本映射到高维向量空间，模型训练时让语义相近的文本对应更近的位置，所以可以「算距离找相似」。
2. **有哪几种 embedding 模型可选？**
   答：云端 API（OpenAI、阿里百炼）、开源本地（bge-m3、bce）两类；要省钱省事选云端中文模型，要数据不出内网选开源自部署。
3. **调用 embedding 的工程坑有哪些？**
   答：模型/维度两侧一致、`text_type` 区分、批量上限、返回按 `text_index` 对齐、状态码检查、token 长度上限、成本。
"""

NOTES["03-qdrant-concepts.md"] = """# Qdrant 入门：集合、点、向量与载荷

## 一句话说清

Qdrant 是专门存向量的数据库：一个集合（Collection）规定了维度和距离算法，每条点（Point）由 id、向量和可过滤的载荷（payload）组成，用 upsert 写入、用 query_points 搜最近邻。

## 要解决的问题

1. MySQL 有索引，为什么不用它做向量检索？
2. Qdrant 里的集合、点、向量、载荷分别是什么？
3. 多用户的知识库，怎么保证 A 搜不到 B 的资料？
4. 写入和检索的代码长什么样？
5. 哪些字段该进 payload，哪些不该？

## 知识地图

```
Qdrant
 ├─ Collection: knowledge_chunks
 │    ├─ size = 1024        （向量维度）
 │    ├─ distance = COSINE  （距离算法）
 │    └─ points[]
 │         ├─ id       : uuid4 字符串
 │         ├─ vector   : [1024 个 float]
 │         └─ payload  : { user_id, doc_category, file_name, chunk_index }
 └─ 检索：query_points(query=问题向量, query_filter=Filter(must=[user_id 条件]), limit=top_k, with_payload=True)
```

## 核心概念

| 概念 | 说明 |
| --- | --- |
| Collection | 相当于一张表：固定向量维度与距离算法 |
| Point | 一条记录 = id + vector + payload |
| Payload | 附着在点上的 JSON 元数据，用来过滤与展示 |
| Payload Index | 给 payload 字段建索引，过滤才快；不建就退化为逐点扫 |
| Filter | `must` / `should` / `must_not`，按 payload 字段过滤 |
| HNSW | 近似最近邻图索引，Qdrant 对 vector 自动建 |
| upsert | 有则更新无则插入，按 id 幂等 |
| wait=True | 同步等待写入完成，便于立刻检索验 |

## 流程与对比

```python
# 建集合（core.py）
QdrantClient(host=settings.qdrant_host, port=settings.qdrant_port)
client.create_collection(
    collection_name="knowledge_chunks",
    vectors_config=VectorParams(size=EMBEDDING_DIM, distance=Distance.COSINE),
)

# 写入（_upsert_chunks）
client.delete(collection_name=..., points_selector=FilterSelector(filter=Filter(
    must=[FieldCondition(key="user_id", match=MatchValue(value=user_id)),
          FieldCondition(key="file_name", match=MatchValue(value=file_name))])))
client.upsert(collection_name=..., points=[
    PointStruct(id=vector_id, vector=vec,
                payload={"user_id": user_id, "doc_category": cat,
                         "file_name": name, "chunk_index": i})
], wait=True)

# 检索（retriever.py）
client.query_points(collection_name=..., query=query_vector,
    query_filter=Filter(must=[FieldCondition(key="user_id", match=MatchValue(value=user_id))]),
    limit=top_k, with_payload=True)
```

**隔离靠 filter，不是靠集合**：所有用户共用一个 Collection，每条点的 payload 带 `user_id`，每次检索都必须带 `user_id` 条件，否则越权。

## 常见误区

- **用 MySQL `LIKE` 做语义检索**：只能匹配字面，换个说法就找不到。
- **在 MySQL 里存向量、全表算余弦**：数据一多就是 O(N×1024) 的暴力扫描。
- **每个用户建一个 Collection**：运维成本爆炸，用户多了管理不过来。
- **检索忘记加 user_id 过滤**：直接看到别人的资料。
- **把几百字原文塞进 payload**：payload 适合少量元数据，正文放 MySQL 用 id 回查。
- **以为 set 了向量就会精确匹配**：HNSW 是近似的，不一定 100% 召回。

## 自测（带答案）

1. Qdrant 里一个集合必须固定哪两件事？
   答：向量维度（size）和距离算法（distance）。
2. 这段代码为什么先 delete 再 upsert？
   答：同一用户同一文件重新上传时先删掉旧的所有块，避免新旧向量混在一起。
3. payload 里存了哪四个字段？各自有什么用？
   答：`user_id` 隔离数据；`doc_category` 过滤文档类型；`file_name` 展示来源与删除定位；`chunk_index` 排序与定位。
4. 多用户隔离是靠什么实现的？
   答：靠每次检索/删除都带 `user_id` 的 FieldCondition 过滤。

## 面试题

1. **为什么向量检索不用 MySQL 做？**
   答：高维向量的相似度是遍历比较，MySQL 的 B+ 树索引帮不上；Qdrant 用 HNSW 图索引做近似最近邻，能在海量向量里毫秒级返回。
2. **Qdrant 的 payload 和向量是什么关系？**
   答：向量负责相似度检索，payload 是随点附带的元数据（这里是 user_id、doc_category、file_name、chunk_index），可过滤、可展示；两者在同一条 Point 上但职责不同。
3. **多租户知识库怎么做隔离？**
   答：单集合 + 每条点写 user_id + 所有查询/删除都强制带 user_id 的 Filter；需要时再按 doc_category 二次过滤；不采用每用户一个集合。
"""

NOTES["04-distance-and-index.md"] = """# 距离算法与 HNSW：相似度怎么算、索引怎么快

## 一句话说清

文本检索默认用余弦相似度（方向越接近越像）；为了不在上亿条向量里逐条比，Qdrant 用 HNSW 多层图近似找最近邻——快，但属于近似召回。

## 要解决的问题

1. 余弦、欧氏、点积三种距离有什么区别，选哪个？
2. 归一化之后余弦和点积为什么一样？
3. Qdrant 的 score 越大越像还是越小越像？
4. HNSW 是什么，为什么比逐个算快？
5. 近似检索会漏召回吗，怎么办？

## 知识地图

```
两个向量的关系
 ├─ 看方向  → 余弦相似度 cos(θ)       ∈ [-1, 1]，1 最像
 ├─ 看距离  → 欧氏距离 ‖a-b‖          越小越像
 └─ 看投影  → 点积 a·b                都归一化后与余弦等价

查找最近邻
 ├─ 暴力：和每条向量算一次            O(N) × 维度
 └─ HNSW：图上贪心逐层逼近            近似、毫秒级
```

## 核心概念

| 指标 | 衡量什么 | 取值方向 | 适用 |
| --- | --- | --- | --- |
| Cosine | 方向夹角 | 1 最像（-1 最不像） | 文本语义检索（代码用这个） |
| Euclidean（L2） | 直线距离 | 越小越像 | 向量本身长度有意义时 |
| Dot product（内积） | 投影 | 越大越像 | 向量已归一化、追求速度 |

**HNSW**（Hierarchical Navigable Small World）要点：
- 分层图，上层稀疏、下层稠密；从最高层入口贪心往下走；
- 近似最近邻（ANN）：换速度，牺牲一点召回率；
- 建索引有参数（m、ef_construct），查询时 `ef` 可以调大换召回；
- 代码里建集合时只写 `VectorParams(size=EMBEDDING_DIM, distance=Distance.COSINE)`，HNSW 是默认自动建立的。

## 流程与对比

```
例：query 问「退款多久到账」的向量与 4 个块的 score
   0.81  0.62  ↑ 高、像
   0.55
   0.12  0.07  ↓ 低、不像
```

- 代码的检索结果按 Qdrant 的 score 直接比阈值（`SCORE_THRESHOLD = 0.4`）：余弦相似度下 score 越大越像，所以 `score < 0.4` 的丢掉。
- **注意不同距离算法 score 方向不同**：欧氏距离越小越近，不能拿同一套阈值硬套。

## 常见误区

- **把余弦距离和余弦相似度混着说**：`1 - cos` 才是距离，越小越像；直接取 `cos` 就是越大越像。
- **以为换了 distance 阈值不用改**：余弦的 0.4 和欧氏的 0.4 完全不是一回事。
- **以为 HNSW 保证精确**：它是近似的，可以对重要的召回用更大的 limit / 或做二次重排。
- **向量没归一化就比点积**：长度大小会污染结果。
- **没做 payload index 就大过滤**：用户多了过滤会慢，要给过滤字段建 payload 索引。

## 自测（带答案）

1. 代码用的距离算法是什么，score 方向如何？
   答：`Distance.COSINE`，余弦相似度 1 最像，所以「score < 0.4 丢弃」是保留高分的。
2. HNSW 的「近似」指什么？
   答：它不保证严格找到最近的那些，而是通过图搜索很快逼近最近邻，牺牲一点召回换速度。
3. 为什么文本检索选余弦而不是欧氏？
   答：文本向量更关心方向（语义）而不是长度，长度受文本长短影响大。
4. 想让召回更全，有哪些旋钮？
   答：调大 HNSW 搜索的 ef 参数、调大 limit/top_k、降低阈值，或做重排。

## 面试题

1. **余弦相似度、欧氏距离、内积怎么选？**
   答：文本检索首选余弦；向量已归一化时余弦与内积等价；长度本身有意义的场景用欧氏。
2. **HNSW 为什么快？**
   答：多层近邻图，上层稀疏可快速跳转，下层精确搜索，贪心走图只需访问一小部分点。
3. **向量检索的召回率怎么保证？**
   答：设合适阈值、调大 top_k 和 ef、必要时二次重排，并用评测集验证召回不是拍脑袋。
"""

NOTES["05-rag-architecture.md"] = """# 知识库的四层架构：MinIO、MySQL、Qdrant 各管什么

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
"""

NOTES["06-parse-clean.md"] = """# 文档解析与清洗：三格式、标题层级、去重门槛

## 一句话说清

入库第一步是把 PDF / DOCX / TXT 抽成纯文本：PDF 用 pypdfium2 逐页取字（提不到字判为扫描件转 OCR），DOCX 用 python-docx 且把标题大纲级别翻成 Markdown 的 `#`，TXT 直接读；随后统一做清洗、过短丢弃、MD5 去重。

## 要解决的问题

1. 三种文件格式分别怎么解析？
2. 为什么 PDF 解析从 PyPDF2 换成了 pypdfium2？
3. Word 的标题样式怎么保留成切块能用的结构？
4. 清洗要去掉哪些噪声？
5. 哪些块不能要？

## 知识地图

```
上传文件
 ├─ .pdf  → pypdfium2 逐页 get_text_range() → join("\\n")
 │            └─ 无文本或平均每页 <20 字 → 判定扫描件 → ocr_pdf(path)
 ├─ .docx → python-docx 逐段；w:outlineLvl 0/1/2 → "# " / "## " / "### "
 └─ .txt  → read_text(encoding="utf-8", errors="ignore")
              ▼
          _normalize：去零宽字符、压空白、合并空行、去页码行
              ▼
          _filter_and_dedupe_chunks：strip → <20 字丢 → MD5 去重
```

## 核心概念

| 概念 | 说明 |
| --- | --- |
| pypdfium2 | PDF 解析库，逐页取文本更快、更稳（代码在用） |
| python-docx | DOCX 解析，可读段落与样式 |
| `w:outlineLvl` | Word 大纲级别：0 → 一级标题，1 → 二级，2 → 三级 |
| 扫描件 | 扫描图片组成的 PDF，没有可提取的文本层 |
| MD5 去重 | 对块内容算哈希，内容完全相同只留一份 |
| 噪声 | 零宽字符、连续空行、单独成行的页码等 |

## 流程与对比

**PDF 的「提取不到文字」判断**

```python
pages = []
for page in pdf:                       # pypdfium2
    text = page.get_textpage().get_text_range()
    pages.append(text)
text = "\\n".join(pages)
# 如果整份没字，或平均每页有效字符 < _SCANNED_PDF_AVG_CHARS(=20) → 走 OCR
```

**DOCX 的标题保结构**：读每个段落的 `w:outlineLvl`，非空就给它前面加 `#` 前缀（0→`# `，1→`## `，2→`### `）。这样一来，下一步递归切块器按 `\\n### `、`\\n## `、`\\n# ` 的优先级切分时，才认得出「这是标题」。

**清洗规则（`_normalize`）**：
- 去零宽字符（`\\u200b`–`\\u200f`、`\\ufeff`）
- 合并连续空格；把 3 个以上连续换行压成 2 个
- 去掉独立成行的页码（如 `12`）
- 去首尾空白

## 常见误区

- **Word 标题是手写的加粗文本**：没设大纲级别 → `w:outlineLvl` 是 None → 拿不到标题层级，只能按正文切。
- **以为所有 PDF 都能提文字**：扫描件没有文字层，需要 OCR。
- **不检查每页字符数**：白页也算一页，会被平均值拉偏；所以用「平均每页 < 20」这类阈值。
- **忘了 dedupe**：PDF 页眉页脚重复、模板话术重复，会变成许多相同块。
- **docx 里的调试 print**：解析时 console 会刷「标题」字样（源码遗留调试输出），不影响功能。

## 自测（带答案）

1. 代码用哪个库解析 PDF？为什么不直接用 PyPDF2？
   答：pypdfium2，逐页 `get_text_range()`；它比 PyPDF2 性能与准确性更好，也支持页渲染给 OCR 用。
2. DOCX 标题层级怎么判断、怎么变成切块用的标记？
   答：读 `w:outlineLvl`（0/1/2）→ 分别加 `# `/`## `/`### ` 前缀。
3. `_filter_and_dedupe_chunks` 的两条门槛？
   答：strip 后长度 < `MIN_CHUNK_LEN`（20）丢弃；MD5 指纹相同的只留一个。
4. 为什么要有「平均每页 < 20 字」的扫描件判定？
   答：正常 PDF 文字层有字，扫描件的文字层是空的或只有很少字符，靠阈值判断转 OCR。

## 面试题

1. **PDF、Word、TXT 三种文档怎么统一成文本？**
   答：PDF 逐页取字（缺字转 OCR）；DOCX 逐段取文并保留标题层级为 Markdown 前缀；TXT 直接 utf-8 读；最后统一 `_normalize` 清洗。
2. **为什么要把 Word 标题转成 `#` 标记？**
   答：喂给递归切块器，让它按标题优先级切分，保证一节的内容不会被切散、标题不会落到别的块。
3. **解析阶段的质量问题有哪些？**
   答：扫描件提不到字、表格串行、页眉页脚重复、标题层级丢失、编码乱码（utf-8 errors=ignore 兜底）。
"""

NOTES["07-chunking-basics.md"] = """# 切块：块多大、重叠多少、按什么边界断

## 一句话说清

文档必须切成几百字的块才能做检索：块太大语义被稀释，块太小上下文碎掉；代码用递归字符切分器，`chunk_size=500`、`chunk_overlap=50`，从大标题到标点逐级回退断点。

## 要解决的问题

1. 为什么不能把一整篇文章作为一个向量？
2. `chunk_size` 与 `chunk_overlap` 各管什么，怎么调？
3. 递归切分器是怎么工作的？
4. 为什么分隔符的顺序是从 `\\n### ` 到空字符串？
5. 切完还要过滤什么？

## 知识地图

```
原文（带 # / ## / ### 标题）
        │ RecursiveCharacterTextSplitter
        │   chunk_size = 500
        │   chunk_overlap = 50
        ▼
  先按 "\\n### " 切 → 片段仍太长？
  再按 "\\n## " 切 → 还是长？
  再按 "\\n# " → "\\n\\n" → "\\n" → "。" → "！" → "？" → "；" → "，" → " " → ""
        ▼
  每个片段 ≤ 500 字；相邻片段间重叠约 50 字
        ▼
  strip → 长度 < 20 丢 → MD5 去重
```

## 核心概念

| 概念 | 说明 |
| --- | --- |
| `chunk_size` | 一个块的最大字符数；代码 `CHUNK_SIZE = 500` |
| `chunk_overlap` | 相邻块重叠的字数；代码 `OVERLAP = 50`（约 10%） |
| RecursiveCharacterTextSplitter | LangChain 的递归字符切分器：按分隔符优先级逐级尝试 |
| 分隔符列表 | `["\\n### ", "\\n## ", "\\n# ", "\\n\\n", "\\n", "。", "！", "？", "；", "，", " ", ""]` |
| `MIN_CHUNK_LEN` | 过短的块没有检索意义，代码里是 20 |

## 流程与对比

**为什么选 500 / 50**

| 块大小 | 问题 |
| --- | --- |
| 太大（2000+） | 一个向量代表太多主题，语义被稀释，召回不精准；还可能超 embedding 的 token 上限 |
| 太小（<100） | 一句话不成段，缺上下文，检索出来的片段答不了问题 |
| 500 字左右 | 一个段落或一个小节，够回答一个具体问题 |

**overlap 的代价与收益**：一句话刚好被切在边界两侧时，两边都有它，不会「都不完整」；代价是存储重复，块数变多。一般取 size 的 10%–15%。

**还能在切块之后做**：去重（相同内容 MD5）、剔除过短块、按来源记录 chunk_index。

## 常见误区

- **直接按固定长度硬切**：一句话被切成两半，语义断裂。
- **不设 overlap**：跨块边界的信息全部丢失。
- **overlap 设成 50%**：大量重复、检索结果一窝蜂。
- **只按 `\\n` 切**：中文长段落没有换行，效果差；所以列表里还有 `。！？；，`。
- **忘了过滤短块**：页眉页脚之类的 5 字碎片会污染检索。

## 自测（带答案）

1. 代码里 `CHUNK_SIZE` / `OVERLAP` 是多少？大约什么比例？
   答：500 / 50，约 10%。
2. 递归切分器与固定长切分器的区别？
   答：递归切分优先在语义边界（标题、段落、句子）断开，只有在片段仍超长时才降级到更细的分隔符，最后才按字符硬切。
3. 分隔符列表中为什么标题在最前面？
   答：标题是结构性边界，先按它切能把一整节保留在同一块里。
4. 切块后还需要做什么？
   答：strip、过短丢弃（<20）、MD5 去重。

## 面试题

1. **RAG 的 chunk 怎么切？**
   答：用递归字符切分器，按标题→段落→换行→句号逗号→单字的优先级断；500 字左右，10% 左右重叠；切完去重、去短块。
2. **chunk_size 和 overlap 怎么定？**
   答：看文档类型和 embedding 的 token 上限；一般 300–800 字、重叠 10%–15%；要实测召回效果，不能只凭感觉。
3. **为什么切块边界会影响检索？**
   答：一个块是一个向量，边界决定了这段文本的语义主题；切歪了，向量不能代表问题要找的内容，检索就不准。
"""

NOTES["08-chunking-advanced.md"] = """# 进阶切块：从句子合并到父子块、LLM 切分

## 一句话说清

递归 500 字是最省事的基线；文档结构复杂时还有句子合并、按结构切、命题化、父子块、摘要辅助、LLM 切分六种升级武器，先看文档有没有结构再决定用哪一种。

## 要解决的问题

1. 讲解里的进阶切块都有哪几种？
2. 什么是「父子块」，为什么检索用它特别合适？
3. 「命题化」和「摘要辅助」想解决什么问题？
4. 什么样的文档不该按字符递归切？
5. 切块策略怎么选？

## 知识地图

```
先问文档有没有结构
  ├─ 有：按结构切
  │     ├─ 按页（PDF）
  │     ├─ 按对话轮次（聊天记录）
  │     ├─ 按时间窗口（日志）
  │     └─ 按列表项 / 表格行
  ├─ 无结构：
  │     递归字符切分（500/50，基线）
  │      └─ 还想更精：
  │            句子边界合并 → 命题化 → 摘要辅助 → LLM 切分
  └─ 想要「检索准 + 回答全」：父子块
```

## 核心概念

| 策略 | 做法 | 适合 |
| --- | --- | --- |
| 句子边界合并 | 先按句号切，再往目标长度合并句子 | 通用，基础 |
| 按结构切 | 按标题/页/轮次/时间窗口/列表项/表格行 | 有天然结构的文档 |
| 命题化（proposition） | 每个句子改写成独立可理解的命题 | 口语化、多指代的文本 |
| 父子块（parent-child） | 检索用小块，命中后取上级大块喂给模型 | 既想要精度又想要上下文 |
| 摘要辅助 | 给每段先生成摘要，摘要也做向量或参与切块 | 长文本、主题跳跃 |
| LLM 切分 | 让模型来判断该在哪断开 | 无结构但语义复杂的文 |

## 流程与对比

**父子块**是这里最有工程价值的一招：

```
原文：一节 2000 字 → 切成 4 个小块（每块 500）+ 1 个父块
检索：拿问题去找 4 个小块 → 命中第 2 块 → 返回它所属的父块（2000 字全给模型）
好处：小块向量精度高，大块上下文完整
代价：多一层父子关系要存（parent_id），父块要冗余存一份
```

**选型口诀**：
1. 先看有没有标题结构 → 有就按结构切；
2. 不明确就上递归字符切分（成本低、效果稳）；
3. 检索不够准 → 换命题化 / 加摘要；
4. 上下文不够全 → 上父子块；
5. 都不行才考虑让 LLM 切（贵、慢、不可复现）。

## 常见误区

- **上来就 LLM 切分**：贵、慢、不可复现；规则能解决就别用模型。
- **以为切得越细检索越准**：细到一句话，缺上下文，模型看不懂。
- **忽略文档天然结构**：Markdown/对话/日志本来有边界，硬用字符切把它抹平。
- **父子块忘了存父块**：只存了子块 id，命中后拼不出 context。
- **摘要和原文混进同一个集合**：检索结果要能回到原文，别把摘要当唯一文本。

## 自测（带答案）

1. 父块与子块分别用来做什么？
   答：子块用来算向量做检索（更精准），命中后返回它的父块给模型（上下文更完整）。
2. 命题化是为了解决什么问题？
   答：口语化文本里一句话常带指代（这个、那个），命题化把它改写成独立可理解的句子，方便检索。
3. 什么情况下用「按结构切」？
   答：文档有明确结构时：带标题的文档、按页的 PDF、按轮的对话、按时间窗的日志。
4. LLM 切分的缺点？
   答：贵、慢、结果不稳定（不可复现），能靠规则解决就不用它。

## 面试题

1. **有哪些切块策略？怎么选？**
   答：递归字符、句子合并、按结构、命题化、父子块、摘要辅助、LLM 切分。先看文档有没有结构 → 递归做基线 → 不够再用命题化/摘要/父子块。
2. **什么是父子块索引？**
   答：用细粒度子块做向量索引以提升召回精度，检索命中子块后取其父块（更大范围的原文）交给模型，兼顾精度与上下文。
3. **为什么说「切块是 RAG 效果的第一决定因素」？**
   答：块是一个向量能代表的语义单元；块切得歪，后面检索与生成都无从补救。
"""

NOTES["09-doc-category.md"] = """# 文档分类：resume、study_material 与 general

## 一句话说清

每份文档有一个 `doc_category`（简历 / 学习资料 / 通用），由用户显式选择优先；没选就按关键词打分推断，全无命中归为 general。分类决定了它在检索时能不能被过滤命中。

## 要解决的问题

1. 为什么文档要分类？
2. 三种分类各自是什么，怎么判断？
3. 显式分类和自动推断冲突时听谁的？
4. 分类错了会怎样？
5. 分类字段在链路的哪些地方被用到？

## 知识地图

```
上传时传 doc_category
      │
      ▼
infer_doc_category(explicit, text)
      ├─ explicit ∈ {resume, study_material, general} → 直接用它
      └─ 否则 → _infer_category_by_content(text)
                    ├─ 关键词计分：简历词 vs 学习词
                    ├─ 两边都为 0 → general
                    ├─ 打平 → resume
                    └─ 谁高取谁
      ▼
写入 resources.doc_category  →  Qdrant payload.doc_category
      ▼
检索：search_similar_chunks(..., doc_category=...) → Filter must 加 FieldCondition
```

## 核心概念

| 分类值 | 含义 | 例子 |
| --- | --- | --- |
| `resume` | 简历 | 工作经历、技能、教育背景、自评 |
| `study_material` | 学习资料 | 知识点、面试题、笔记、教程 |
| `general` | 通用文档 | 无法归类或用户没选又没命中关键词 |

常量：`CATEGORY_RESUME = "resume"`、`CATEGORY_STUDY = "study_material"`、`CATEGORY_GENERAL = "general"`。

**推断规则（`_infer_category_by_content`）**：
- 用两张关键词表给文本打分；
- 两个分数都是 0 → `general`；
- 打平 → 偏向 `resume`；
- 否则取分数高的一类。

## 流程与对比

**为什么要分类**：同样问「怎么准备面试」，简历面试官和「学习资料」问答用的语气、要检索的资料完全不同；把无关类型过滤掉，召回更纯，答得更对。

**在链路里被用到两处**：
1. 写入时：`doc_category` 写进 `resources` 和 Qdrant `payload`（`_upsert_chunks` 的 payload 字段）；
2. 检索时：`search_similar_chunks(..., doc_category=None)`，传了就在 `must` 里追加 `FieldCondition(key="doc_category", match=MatchValue(value=doc_category))`。

## 常见误区

- **分类只在 query 用、文档不存**：文档没有 `doc_category`，过滤无从谈起。
- **用户选了还被覆盖**：显式优先，代码里 `explicit in SUPPORTED_CATEGORIES` 就直接返回，不再推断。
- **关键词表越长越好**：关键词多会误判（比如「简历」里出现「学习」），要控制精度。
- **把 general 当垃圾桶**：所有没命中的丢 general，检索时又没过滤它，结果混在一起。
- **改了分类却忘了旧向量**：改 `resources.doc_category` 后，Qdrant payload 不同步，过滤会漏掉。

## 自测（带答案）

1. 三个分类的取值是什么？
   答：`resume`、`study_material`、`general`。
2. 推断时两边分数打平怎么判？
   答：偏 `resume`；两个分数都为 0 归 `general`。
3. 用户显式传了 `doc_category` 还推断吗？
   答：不推断了；显式值在白名单里就直接用（`infer_doc_category` 的第一分支）。
4. 分类在检索时怎么起作用？
   答：`search_similar_chunks` 的 `doc_category` 参数会追加一个 `FieldCondition(key="doc_category", ...)` 过滤。

## 面试题

1. **知识库的文档分类怎么设计？**
   答：常见做法是枚举值 + 显式优先 + 规则兜底（关键词评分、AI 分类），本文代码就是 `infer_doc_category` 这套；存 `resources.doc_category` 并复制到向量库 payload 供过滤。
2. **分类对 RAG 的效果影响大吗？**
   答：大。分类过滤能显著减少噪声（简历 vs 学习资料混检会答偏）；分类错会把正确文档挡在门外。
3. **分类改错了怎么办？**
   答：要同步改 `resources` 和 Qdrant payload 的 `doc_category`（只改一张表会导致过滤不一致）；必要时重新 ingest。
"""

NOTES["10-embed-and-upsert.md"] = """# 向量化与 Qdrant 写入：批量 10 条、先删后插、payload 四字段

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
"""

NOTES["11-ingest-service-dual-store.md"] = """# 入库服务与双库写入：事务边界在哪、失败了怎么办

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
    db.query(KnowledgeChunk).filter(KnowledgeChunk.resource_id == resource_id)\\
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
"""

NOTES["12-upload-frontend-acceptance.md"] = """# 上传接口与前端：一次成功的上传长什么样

## 一句话说清

前端 `uploadDocument(file, docCategory)` 把文件与 `doc_category` 用 FormData 发到 `POST /upload/file`；后端存文件、写 resources、同步走 RAG 入库，返回 `resource_id` 等字段——「上传成功」不等于「入库成功」，验收要把 Qdrant 和 MySQL 都看一眼。

## 要解决的问题

1. 前端上传接口怎么调，传哪些参数？
2. 后端 `/upload/file` 的入参与返回有哪些字段？
3. 上传成功后，怎么验证真的入库了？
4. 重复上传同一文件会怎样？
5. 验收时最容易漏什么？

## 知识地图

```
前端 Upload（组件在 ChatInput.vue）
   │  uploadDocument(file, docCategory)
   │  FormData: file, upload_purpose=0, storage_scene=0, doc_category
   ▼
POST /upload/file   (multipart/form-data)
   │  UploadService.save_file → (resource, is_deduplicated)
   │  if resource.resource_type == RESOURCE_TYPE_FILE:
   │        file.file.seek(0)
   │        RagService.ingest_from_bytes(..., resource_id=resource.id, ...)
   ▼
返回 { message, resource_id, file_path, file_hash, resource_type,
       storage_scene, upload_purpose, doc_category, expire_time,
       is_deduplicated, avatar_url }
```

## 核心概念

| 字段 | 说明 |
| --- | --- |
| `doc_category` | 前端三选一：`resume` / `study_material` / `general` |
| `upload_purpose` | 0 = 文档用途；1 = 头像 |
| `storage_scene` | 0 = 文档场景；3 = 头像场景 |
| `is_deduplicated` | 是否命中了 `file_hash + user_id` 的重复文件 |
| `resource_id` | 后续操作要用的资源 ID |
| `resource_type` | 0 文件、1 图片、2 音频（只有文件才走 RAG） |

## 流程与对比

**验收清单（上传后逐条打勾）**

| # | 检查项 | 怎么验 |
| --- | --- | --- |
| 1 | PDF / DOCX / TXT 都能上传 | 各传一份，看 201 |
| 2 | 支持的格式限制 | 传 .exe 之类应被拒 |
| 3 | 必须分类 | 选 resume / study_material / general 各传一份，`doc_category` 回显正确 |
| 4 | 资源行 | `resources` 有 row，`file_hash`、`user_id` 对 |
| 5 | 切块行 | `knowledge_chunks` 有该 resource 的块，chunk_index 从 0 递增 |
| 6 | 向量点 | Qdrant 里能按 payload 的 `user_id + file_name` 搜到点，点数 = 块数 |
| 7 | 对得上 | 每个块的 `vector_id` 在 Qdrant 中存在（一一对应） |
| 8 | 去重 | 同用户同文件再传 → `is_deduplicated=true` |
| 9 | 隔离 | A 用户检索不应看到 B 用户的块 |
| 10 | 检索冒烟 | 用文档里的原句当问题搜，score 明显高于 0.4 |

**重复上传的行为**：资源层按 `file_hash + user_id` 唯一判重（`is_deduplicated`）；RAG 层无论是否去重，只要是文件类型都会再走一遍 `ingest_from_bytes`（先删旧向量、再写新块）。

## 常见误区

- **只看接口 200 就当成功**：要确认 Qdrant 与 MySQL 都写进去了。
- **忘了 `file.file.seek(0)`**：文件指针已被存储层读过，不回到开头再读就是空。
- **头像上传复用文档接口**：用 `upload_purpose=1` + `storage_scene=3`，不进 RAG。
- **以为上传接口是异步**：代码是同步 `ingest_from_bytes`，大文件会很慢。
- **忽略 `is_deduplicated`**：以为重复上传一定写了新向量。

## 自测（带答案）

1. 前端上传文档的 FormData 里有哪几个字段？
   答：`file`、`upload_purpose=0`、`storage_scene=0`、`doc_category`。
2. 上传成功后哪两处能证明入库成功？
   答：MySQL `knowledge_chunks` 有新块；Qdrant 按 `user_id + file_name` 能过滤到对应的点，且数量一致。
3. 同一文件重复上传，前后端分别有什么体现？
   答：`is_deduplicated=true`；RAG 侧仍会重新 ingest（先删旧向量再写）。
4. 为什么只有文件的 `resource_type` 才走入库？
   答：图片/音频不切块不 embedding，不入知识库。

## 面试题

1. **设计一个文件上传接口需要返回什么？**
   答：`resource_id`、存储路径、`file_hash`、类型、分类、去重标记、过期时间等；前端凭 resource_id 继续后续操作。
2. **怎么验收一个「文档已入库」？**
   答：不只看上传 200，要三查：MySQL 有 resource 与 chunks、Qdrant 有等量的点且 payload 正确、用原文段落做检索冒烟能命中。
3. **上传慢在哪一步？**
   答：解析 + 切块 + 调 embedding（网络、分批）+ Qdrant 写入，都是同步串行；可改异步后台任务。
"""

NOTES["13-summary.md"] = """# 总结：知识库构建的五条主干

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
"""

README = """# 知识库构建：从文档到可检索的向量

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
"""

if __name__ == "__main__":
    for name, content in NOTES.items():
        (OUT / name).write_text(content.lstrip("\n"), encoding="utf-8")
        print("wrote", name, len(content.splitlines()), "lines")
    (OUT / "README.md").write_text(README.lstrip("\n"), encoding="utf-8")
    print("wrote README.md", len(README.splitlines()), "lines")
    print("total files:", len(list(OUT.glob("*.md"))))
