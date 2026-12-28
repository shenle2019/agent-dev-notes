# Embedding 与向量模型：语义相近，坐标相近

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
