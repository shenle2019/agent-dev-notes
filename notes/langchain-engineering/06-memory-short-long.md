# 记忆：短期靠缓冲窗口，长期靠 RAG

## 一句话说清

**短期记忆**把几轮对话原样放进内存（或窗口），让模型「还接得上话」；**长期记忆**把知识切块、向量化、存进向量库，用 RAG 按需检索——两件事不是一个东西。

## 要解决的问题

1. 多轮对话模型为什么「失忆」，它本身不是有上下文窗口吗？
2. `ConversationBufferMemory` 和 `ConversationBufferWindowMemory` 该怎么选？
3. RAG 的完整流程是什么，入库和问答各做什么？
4. FAISS / Chroma / Pinecone / Milvus 怎么选？

## 知识地图

```
短期记忆（会话内）
  ConversationBufferMemory         存全部历史 → 简单但会涨 token
  ConversationBufferWindowMemory  只留最近 k 轮 → 控成本
        save_context / load_memory_variables
长期记忆（跨会话 / 海量知识）
  文档 → TextLoader → CharacterTextSplitter(chunk_size, chunk_overlap)
       → Embeddings → 向量库（Chroma 等）→ as_retriever(k=3)
  问答：问题 → 相似度检索 → 最相关片段拼进 Prompt → LLM 回答
```

## 核心概念

| 概念 | 说明 |
| --- | --- |
| 短期记忆 | 保存当前、最近几轮的对话历史；有窗口上限 |
| 长期记忆 | 通过 RAG 把外部文档/历史经验按需检索出来 |
| Buffer Memory | 不裁剪，全量保留历史；适合短对话 |
| Window Memory | 只保留最近 k 轮；`k=5` 表示留 5 条消息对（按实现为交互轮次） |
| RAG | Retrieval-Augmented Generation：先检索、再生成 |
| Embedding | 把文本变成向量，语义相近的向量距离近 |
| Retriever | 给定查询返回 top-k 相关文档块，`search_kwargs={"k": 3}` |

## 流程与对比

**RAG 两条路**

```python
# 入库
from langchain_community.document_loaders import TextLoader
from langchain_text_splitters import CharacterTextSplitter
from langchain_community.vectorstores import Chroma
from langchain_openai import OpenAIEmbeddings

docs = TextLoader("data/knowledge.txt").load()
chunks = CharacterTextSplitter(chunk_size=1000, chunk_overlap=0).split_documents(docs)
db = Chroma.from_documents(chunks, OpenAIEmbeddings(), persist_directory="./chroma_db")

# 问答
retriever = db.as_retriever(search_kwargs={"k": 3})
```

**四种向量库对比**（按资料中的定位）

| 向量库 | 特点 | 适合 |
| --- | --- | --- |
| FAISS | 开源、嵌入应用、速度快 | 小规模、本地实验 |
| Chroma | 开源、本地/云端、轻量易上手 | 教学与中小项目 |
| Pinecone | 闭源 SaaS，零部署高可用 | 不想运维的线上服务 |
| Milvus | 开源、全场景、企业级 | 大规模生产 |

**Buffer 与 Window 的取舍**：轮次少（≤5 轮）用 Buffer；对话长用 Window 或摘要压缩。工程化后往往不在内存里存，而是「数据库历史 + 字符预算裁剪 + 摘要」。

## 常见误区

- **以为模型有上下文窗口就不会失忆**：每次 API 调用是无状态的；不带历史就等于新对话。
- **历史塞得越多越好**：token 成本线性涨、注意力会稀释，反而抓不住重点。
- **RAG 只做检索不做拼接**：检索出的片段要拼进 Prompt 再让模型回答，并注明来源。
- **`chunk_overlap=0` 当最佳实践**：只是简单样例的取值；实际有重叠能避免答案被切在边界上。

## 自测（带答案）

1. `save_context(input, output)` 与 `load_memory_variables({})` 各做什么？
   答：前者存一轮问答，后者读出全部历史（供注入 Prompt）。
2. 长期记忆为什么常用「向量库 + 检索」而不是直接全量塞给模型？
   答：知识量大且与当前问题无关的居多；按相似度只取相关片段，更省 token、更准。
3. `CharacterTextSplitter(chunk_size=1000, chunk_overlap=0)` 两个参数分别是什么？
   答：每块字符上限、相邻块重叠字符数。
4. 说出一个「短期记忆工程化」的例子。
   答：历史存数据库，按字符预算保留最近若干轮；超预算用摘要代替旧轮次（后端的 MemoryService 就是这样）。

## 面试题

1. **短期记忆与长期记忆分别怎么实现？** 答：短期是当前会话最近若干轮，存内存/Redis/数据库后注入 Prompt；长期是文档向量化后按查询检索（RAG）或画像/摘要等结构化记忆。
2. **RAG 什么时候会答错？** 答：检索没命中（知识不在库或切块不好）、召回片段互相矛盾、Prompt 没限定「不知道就说不知道」。
3. **如何控制多轮对话的成本？** 答：窗口裁剪、摘要滚动、按字符预算裁、只检索相关片段。
