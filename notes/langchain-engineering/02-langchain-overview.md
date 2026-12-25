# LangChain 是什么：大模型的「管家」，不是大模型

## 一句话说清

LangChain 是一个用于开发大语言模型（LLM）应用的框架：它不提供模型，而是把「模型调用」升级成**可组合、可控制、可扩展**的应用系统。

## 要解决的问题

1. 已经能直接调 OpenAI / DeepSeek 的接口了，为什么还要 LangChain？
2. LangChain 补上了大模型哪四块短板？
3. 什么情况下必须用它，什么情况下没必要？
4. `langchain`、`langchain-core`、`langchain-community`、`langchain-openai`、`langchain-classic` 这些包各管什么？

## 知识地图

```
LangChain ＝ LLM 应用开发框架
  ├─ 不是模型，是「连接器 + 总指挥」
  ├─ 补的四块短板：知识过时 · 不懂私有数据 · 不会调工具 · 长对话失忆
  ├─ 适合：输出稳定、分步任务、最新/私有数据、防出错、固定格式、长对话
  ├─ 不适合：一次性闲聊、轻量自用脚本、无依赖的极简提问
  └─ 包结构：
       langchain           高层编排
       langchain-core      Runnable、消息、Prompt 等核心抽象
       langchain-openai    ChatOpenAI 等模型接入
       langchain-community 社区集成（向量库、工具、记忆存储）
       langchain-classic   0.x 时代的旧 API 兼容层（LLMChain 等）
```

## 核心概念

| 概念 | 说明 |
| --- | --- |
| LLM 应用开发框架 | 面向大模型应用的组件库 + 编排层，统一模型、提示词、记忆、工具、回调的接口 |
| ChatModel | 面向对话的模型封装（`ChatOpenAI` 等），统一 `invoke / stream / batch` |
| ChatPromptTemplate | 用角色化消息（system / human / ai）拼提示词的模板 |
| Runnable | 统一的可执行单元接口，可用 `|` 组合成链 |
| LCEL | LangChain Expression Language，用管道符声明式串起组件 |
| 模型适配器 | 把各厂商不同接口包成同一 `invoke` 契约，换模型只换导入与构造参数 |

## 流程与对比

**直接调用 vs LangChain**

| 维度 | 直接调用（没人管） | LangChain（管家管着） |
| --- | --- | --- |
| 稳定性 | 格式乱、易跑偏、出错直接崩 | 统一接口、可重试、可回退 |
| 能力范围 | 单次问答，记忆短 | 记忆 + 工具 + 多步编排 |
| 适用场景 | 个人简单调用 | 生产级项目、对接私有 / 实时数据 |

**什么时候必须上 LangChain（满足任意一条）**

- 输出要稳定、不能跑偏（如固定格式的题目生成）
- 任务要分步完成（先分析 → 再计划 → 再检查）
- 需要最新数据或私有数据（接题库、接公司知识库）
- 面向外部用户，要防出错、防崩溃
- 需要固定格式输出，给前端渲染或后端入库
- 多轮对话，需要记住上下文

**什么时候没必要**

- 临时单次闲聊 / 查询
- 自用轻量脚本（翻译、摘要）
- 无依赖、无后续步骤、逻辑线性的极简提问

口诀：**简单自用用原生，正经项目用 LangChain。**

## 常见误区

- **把 LangChain 当大模型**：它不含模型权重，只是应用框架。
- **以为用了 LangChain 输出就稳定**：它提供的是编排能力，硬约束（schema 校验、重试）要自己补。
- **一上来就堆 Agent**：能用固定链（Chain）解决的，不必上需要自主决策的 Agent。
- **版本混着用**：1.x 里 `LLMChain`、`ConversationBufferMemory`、`initialize_agent` 等 0.x 写法迁到了 `langchain-classic`；新代码直接用 `ChatPromptTemplate | ChatModel` 更干净。

## 自测（带答案）

1. 用一句话说明 LangChain 是什么、不是什么。
   答：它是 LLM 应用开发框架；不是大模型，也不提升模型本身的能力。
2. 大模型的四个「天生短板」是什么？
   答：知识过时、不懂私有数据、无法调用外部工具、长对话失忆。
3. 判断：一个只跑一次的翻译脚本，值得上 LangChain 吗？
   答：不值得，直接调原生接口即可。
4. `langchain-openai` 包的作用？
   答：提供 OpenAI 兼容接口的 ChatModel（如 `ChatOpenAI`），可指向 DeepSeek 等兼容端点。

## 面试题

1. **LangChain 解决了什么问题？** 答：把模型、提示词、记忆、工具、回调统一成可组合的组件，让 LLM 应用可维护、可扩展。
2. **你怎么选型——原生调用还是 LangChain？** 答：看有没有多步编排、记忆、工具、稳定性和固定格式的要求；一次性自用任务用原生。
3. **1.x 和 0.x 最大的写法差异？** 答：LCEL 管道（`prompt | llm | parser`）取代了 `LLMChain` / `initialize_agent` 等类；旧类在 `langchain-classic` 兼容层里。
