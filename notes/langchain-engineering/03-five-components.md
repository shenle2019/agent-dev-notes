# 五大核心组件：LLM、Prompt、Memory、Chains、Agent

## 一句话说清

LangChain 把构建智能应用需要的东西拆成五块积木：**LLM 负责算，Prompt 负责问，Memory 负责记，Chains 负责串，Agent 负责决定下一步做什么**。

## 要解决的问题

1. 五个组件各自解决什么痛点，边界在哪？
2. 一个「智能面试题生成系统」该把它们放在链路的什么位置？
3. 什么时候用 Chains，什么时候才需要 Agent？
4. 这些 API 在 1.x 里还叫这些名字吗？

## 知识地图

```
             ┌─────────── Prompt（怎么说） ───────────┐
  用户输入 → │ ChatPromptTemplate（system / 变量）      │ → LLM（谁来答） → 输出
             └───────────────────────────────────────┘
                              ↑ 读                                  ↓ 写
                         Memory（记住什么）
  Chains ＝ 把上面的步骤按固定顺序串起来（prompt | llm | parser）
  Agent  ＝ 在 Chains 之上，让模型自己决定「下一步用哪个工具」
```

| 组件 | 定位 | 解决的痛点 | 关键 API（0.x 风格） |
| --- | --- | --- | --- |
| LLM | 核心引擎、模型封装 | 各家 SDK 接口不一、换模型要重写 | `ChatOpenAI(...).invoke()` |
| Prompt Template | 沟通桥梁、提示词模板 | 提示词写死、无法动态注入 | `PromptTemplate` / `ChatPromptTemplate`、`MessagesPlaceholder` |
| Memory | 上下文感知、记忆历史 | 多轮对话「失忆」 | `ConversationBufferMemory.save_context / load_memory_variables` |
| Chains | 流程自动化、链式调用 | 单次调用干不了多步依赖任务 | `LLMChain`、`SequentialChain`、`output_key` |
| Agent | 自主决策 | 固定流程应付不了开放动态场景 | `initialize_agent`、`load_tools`、`agent.run` |

## 核心概念

**LLM —— 统一调用接口。** 同一段 `invoke` 逻辑，换模型只换导入的类与构造参数；业务代码与厂商解耦。

```python
from langchain_openai import ChatOpenAI

llm = ChatOpenAI(model="deepseek-chat", temperature=0.7, base_url="https://api.deepseek.com")
print(llm.invoke("介绍一下 LangChain 的 LLM 组件"))
```

**Prompt Template —— 可复用、可动态传参的提示词。** 用 `{变量名}` 占位，`format()` 渲染。

```python
from langchain_core.prompts import ChatPromptTemplate

prompt = ChatPromptTemplate.from_messages([
    ("system", "你是面试题生成专家，难度 {difficulty}。"),
    ("human", "生成 {num} 道 Python 题。"),
])
msgs = prompt.format_messages(difficulty="中等", num=3)
```

**Memory —— 把历史对话存下来，下次调用前带上。** `save_context(input, output)` 写入一轮，`load_memory_variables({})` 读出历史。

**Chains —— 把「大纲 → 正文 → 润色」这种多步依赖串起来。** `output_key` 决定上一步输出叫什么名字、供下一步引用。现代写法是 LCEL：

```python
from langchain_core.output_parsers import StrOutputParser

chain = prompt | llm | StrOutputParser()
chain.invoke({"difficulty": "中等", "num": 3})
```

**Agent —— 让模型自己决定「用哪个工具、下一步做什么」。** 它是 Chains 的智能升级版，适合需要动态判断的开放场景。

```python
from langchain.agents import initialize_agent, load_tools

tools = load_tools(["llm-math", "serpapi"], llm=llm)
agent = initialize_agent(tools, llm, agent="conversational-react-description")
agent.run("今天 2026/4/13，到年底还有多少天？")
```

> 注意：上面的 `initialize_agent` / `LLMChain` / `ConversationBufferMemory` 是 0.x 写法，在 1.x 里位于 `langchain-classic`。

## 流程与对比

**智能面试题生成系统——六步串起五个组件**

1. **Memory 加载**：取出学生历史做题记录，避免重复出题。
2. **Prompt Template**：按画像拼出提示词（「为 Python 初学者生成 3 道中等难度题」）。
3. **LLM**：生成结构化题目与答案。
4. **Agent**：判断题目质量，自主调用工具（联网查最新考点 / 代码执行器验证）。
5. **Chains**：把「加载 → 生成 → 调用 → 验证 → 输出 → 存储」串成工作流。
6. **Memory 更新**：保存新题与作答记录，供下次出题使用。

**组件关系（从下往上叠）**

| 叠加 | 得到什么 |
| --- | --- |
| LLM + Prompt | 基础对话：能按模板提问 |
| + Chains | 固定流程自动化：多步依赖任务 |
| + Memory | 上下文感知：多轮连贯对话 |
| + Agent | 自主决策：动态选工具、自我纠偏 |

**Chains vs Agent**：流程固定、步骤已知 → Chain；需要模型在运行时判断「下一步做什么、用哪个工具」→ Agent。Agent 自由度更高，也更难测、更贵。

## 常见误区

- **以为装好 LangChain 就自动有记忆**：Memory 要显式接进链，不接就没有。
- **把整个应用写成一个大 Prompt**：应拆成「系统角色 + 变量数据 + 历史 + 当前输入」四段，便于复用和注入。
- **该用 Chain 的时候上 Agent**：步骤固定时用 Chain，确定性更高、token 更省。
- **用到旧 API 却装的 1.x**：`LLMChain` 等需要 `langchain-classic`，或直接改成 LCEL 写法。

## 自测（带答案）

1. 五个组件各自一句话职责是什么？
   答：LLM 生成；Prompt 组织输入；Memory 存历史；Chains 串流程；Agent 自主选下一步。
2. LCEL 写法下，一条链长什么样？
   答：`chain = prompt | llm | StrOutputParser()`，用 `.invoke()` / `.stream()` 执行。
3. `MessagesPlaceholder("history")` 的作用？
   答：在模板里预留历史消息的位置，运行时把 Memory 里的消息列表塞进去。
4. 什么时候选 Chain 不选 Agent？
   答：步骤固定、路径已知时；Agent 留给需要动态选工具和分支判断的场景。

## 面试题

1. **LangChain 的记忆组件和「直接把历史拼进 prompt」有什么区别？** 答：Memory 负责怎么存、怎么取、何时裁剪；模板只负责把取出的消息按角色插到正确位置。工程化项目里常把历史放到数据库 / Redis，再自己组装消息，本质相同。
2. **Chain 和 Agent 的边界？** 答：Chain 是固定编排，Agent 是让模型在运行时决定步骤与工具；前者确定性强，后者适应性好。
3. **为什么 Prompt 要用模板而不是拼字符串？** 答：变量声明清晰、可复用、可校验缺参，也避免手动拼串出错。
