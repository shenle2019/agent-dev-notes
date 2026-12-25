# LangChain 工程化落地

从「为什么直接调大模型不稳」，到五大核心组件，再到把模型 / 提示词 / 记忆拆成三层接进 FastAPI，最后用 SSE 流式与 Markdown 渲染做出能用的对话体验。

## 篇目

| # | 篇 | 一句话 |
| --- | --- | --- |
| 01 | [为什么直接调大模型不够](01-why-langchain.md) | 随机性、软约束、没有流程管控——所以要一层「管家」 |
| 02 | [LangChain 是什么](02-langchain-overview.md) | LLM 应用开发框架，不是模型；说清何时用、何时不用 |
| 03 | [五大核心组件](03-five-components.md) | LLM 负责算、Prompt 负责问、Memory 负责记、Chains 负责串、Agent 负责决定 |
| 04 | [模型参数调优](04-model-parameters.md) | 基础配置 / 采样生成 / 请求稳定三组旋钮，对症下药 |
| 05 | [提示词模板与 LCEL](05-prompt-template.md) | ChatPromptTemplate + MessagesPlaceholder，管道符串成链 |
| 06 | [记忆：短期与长期](06-memory-short-long.md) | 短期靠缓冲窗口，长期靠 RAG |
| 07 | [轻量 AI Agent 五阶段](07-mini-agent.md) | 基础对话 → 本地库 → 联网 → 记忆 → 流式的层层叠加 |
| 08 | [从单文件到工程化](08-projectized-agent.md) | 模型 / 提示词 / 记忆三层 + FastAPI 接入 |
| 09 | [模型层实战](09-backend-llm-layer.md) | 一个工厂字典收拢模型供应商，缺 Key 早报错 |
| 10 | [提示词层实战](10-backend-prompt-layer.md) | 历史注入、花括号转义、RAG 片段前置、LCEL 链 |
| 11 | [记忆层实战](11-backend-memory-service.md) | Instant / Working / LongTerm 三层 + 统一 load_context |
| 12 | [流式对话与 SSE](12-stream-sse.md) | start / delta / done / error，`finally` 必回写 |
| 13 | [Markdown 渲染](13-markdown-rendering.md) | MarkdownIt 管结构，Prism 管高亮，缓存管性能 |
| 14 | [总结](14-summary.md) | 全景图 + 参数速查 + 三个高频坑 |

## 读法

- 01 → 02 → 03：先明白问题、定位和五块积木。
- 04 → 05 → 06：参数的三个旋钮、提示词模板、短期与长期记忆。
- 07 → 08：一个最小 Agent 的五阶段，再把它拆成三层。
- 09 → 10 → 11 → 12：对着后端真实代码读模型层、提示词层、记忆层、流式。
- 13 → 14：前端渲染，最后用总结把地图合上。

## 主线

```
为什么需要框架（痛点）
   → 五大组件（LLM / Prompt / Memory / Chains / Agent）
   → 参数与模板（temperature / ChatPromptTemplate / LCEL）
   → 记忆（Buffer / Window / RAG）
   → 五阶段 mini Agent
   → 三层工程化 + FastAPI
   → SSE 流式 + Markdown 渲染
```
