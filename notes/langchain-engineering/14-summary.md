# LangChain 工程化落地 · 总结

## 一句话说清

这一整套的主线是：**原生调用的不确定性 → 用框架的组件与链条把「提示词、模型、记忆、工具、校验」编排起来 → 用分层工程化成可维护的服务 → 用流式与 Markdown 把体验做出来。**

## 要解决的问题

1. 这一章从头到尾到底在解决什么？
2. 哪个组件属于哪个阶段，能不能画出一张全景图？
3. 要让这套东西上线并长期维护，哪些坑必须提前踩？
4. 拿哪些自检问题来检验自己真的懂了？

## 知识地图

```
问题认知 → 框架入门 → 底层原理 → 参数调优 → 极简实操 → 工程化落地 → 前端美化渲染
   │          │         │          │        │          │             │
 痛点/软硬    LangChain  五大组件  temperature  mini_Agent  llm/prompt/   MarkdownIt
 约束        定位/边界   LLM Prompt Memory    五阶段叠加   memory 三层     Prism 缓存
                        Chains Agent          本地库/搜索  SSE 流式
```

**完整链路（一次对话）**

```
用户输入 → 鉴权/校验 → 历史（MemoryService：短期+工作+长期）
   → ChatPromptTemplate（system + history + human）
   → ChatModel（ChatOpenAI，streaming）→ SSE: start / delta… / done
   → finally 回写数据库 + 更新工作记忆
   → 前端逐块拼接 → renderMarkdownCached → MarkdownIt + Prism → v-html 显示
```

## 核心概念

| 阶段 | 关键结论 |
| --- | --- |
| 问题 | 大模型的随机性、软约束不保证、无流程管控 → 需要「硬约束 + 全流程管控」 |
| 定位 | LangChain 是 LLM 应用开发框架，不是模型；简单自用用原生，正经项目用 LangChain |
| 五大组件 | LLM（谁来答）· Prompt（怎么问）· Memory（记什么）· Chains（怎么串）· Agent（下一步做什么） |
| 参数调优 | 基础配置 / 采样生成 / 请求稳定三类；temperature、max_tokens、timeout、retry、streaming |
| 极简实操 | 五阶段：基础对话 → 本地知识库 → 联网搜索 → 对话记忆 → 流式输出 |
| 工程化 | 三层解耦（模型/提示词/记忆）+ FastAPI；`build_stream_chain_context` 返回 (chain, inputs) |
| 流式 | SSE 四事件；`finally` 必回写；成功才追加工作记忆 |
| 前端 | MarkdownIt 结构 + Prism 高亮 + `try/catch` 降级 + `Map` 缓存（上限 200） |

## 流程与对比

**五大组件的关系：按需叠加**

| 有 | 就能 |
| --- | --- |
| LLM + Prompt | 一问一答，指令可模板化 |
| + Chains | 多步自动化 |
| + Memory | 多轮连续对话 |
| + Agent | 动态选择工具（更贵也更难测） |
| + 流式 / 结构化输出 / 日志 | 可上线、可观测 |

**参数速查表**

| 想要 | 调什么 |
| --- | --- |
| 输出更稳定 | ↓ temperature |
| 回答更长 / 更短 | ↑/↓ max_tokens |
| 少重复 | ↓ frequency_penalty（若支持） |
| 请求更稳 | timeout、max_retries、流式 |
| 结果可追溯 | 日志、`stream_usage`（若支持） |

**三个「顺手写出来就是坑」的地方**

1. Prompt 里的 JSON 示例 → 花括号要转义。
2. 流式生成异常 → `finally` 里照常把 `response_text` 写回。
3. 模型 Markdown 直接 `v-html` → XSS 面；`html:true` 要慎用。

## 常见误区

- **把 LangChain 当银弹**：它给的是编排；硬约束（schema 校验、超时、重试、兜底）要代码自己补。
- **把所有历史都塞进 Prompt**：要按字符预算 / 窗口 / 摘要三层处理。
- **只做流式不做回写**：用户看到的和数据库对不上。
- **模型输出直接当 HTML**：渲染前消毒；高亮要降级。

## 自测（带答案）

1. 为什么说「提示词是软约束」？硬约束有哪些手段？
   答：自然语言不能强制；硬约束用 schema 校验、解析失败重试、超时重试、状态机、输出后处理。
2. 五大组件分别解决什么？
   答：LLM 统一模型调用；Prompt 模板化输入；Memory 记住历史；Chains 串流程；Agent 自主选工具。
3. 工程化的三层分别是什么、各管什么？
   答：模型层（创建实例）、提示词层（模板与链）、记忆层（历史与 RAG）。
4. 流式对话中，后端有哪几个关键动作？
   答：占位落库拿 message_id → SSE start → 逐个 delta → finally 回写 → 成功则更新记忆 → done/error。
5. Markdown 渲染的三个安全/稳定点？
   答：高亮异常降级转义、按需加载语言包、防 XSS（消毒或不用 html:true）。

## 面试题

1. **你怎么把一个单文件 Demo 变成能上线的 LLM 应用？** 答：分三层（模型/提示词/记忆）+ 统一配置 + FastAPI 接口 + 可观测（日志/耗时）+ 流式与错误处理 + 测试。
2. **LangChain 的 Memory 和 RAG 的区别？** 答：Memory 管当前会话/用户上下文；RAG 面向外部知识库，按查询检索片段。
3. **长对话越来越慢/贵，你如何诊断与优化？** 答：看历史字符数、token 用量、检索 top-k；用窗口、摘要、字符预算、只带相关片段、缓存渲染。
4. **如果不用 LangChain，这套架构还成立吗？** 答：成立，组件抽象（Runnable/消息类型）只是便利；核心是分层、模板化、记忆治理、流式与校验。
