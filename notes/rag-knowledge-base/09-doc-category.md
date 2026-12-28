# 文档分类：resume、study_material 与 general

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
