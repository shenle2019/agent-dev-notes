# -*- coding: utf-8 -*-
"""第 7 主题 LangChain 工程化落地：前半部分笔记（01-07）。"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "notes" / "langchain-engineering"
ROOT.mkdir(parents=True, exist_ok=True)

FILES = {}

FILES["01-why-langchain.md"] = r"""# 为什么直接调大模型不够：随机性、软约束与缺失的流程管控

## 一句话说清

大模型只会按概率「续写」下一个词，单靠提示词只能做到「大概率听话」；要让它稳定交付，必须在模型外面加一层负责编排、记忆、校验和兜底的「管家」——LangChain 就是这层管家。

## 要解决的问题

1. 面试题生成总跑偏、难度忽高忽低，多轮对话还丢上下文，根因到底是什么？
2. 「把提示词写得更细」为什么解决不了问题？
3. 随机性、缺乏硬约束、没有流程管控——这三件事分别卡在哪一步？
4. LangChain 在这套体系里是什么角色，又**不是**什么角色？

## 知识地图

```
业务表现
  ├─ 面试题跑偏：题型混入无关内容 / 难度忽高忽低 / 多轮对话记忆丢失
  └─ 学习计划：与基础水平不匹配 / 空泛没拆解 / 没有验收标准
        ↓
三个根因
  ├─ 天生随机性     —— 大模型是「大型猜词器」，输出不唯一
  ├─ 缺乏硬约束     —— 未指定约束时，模型优先追求语句通顺
  └─ 缺失流程管控   —— 原生调用「裸奔」：无超时兜底、无失败重试
        ↓
两种约束
  ├─ 软约束：写在提示词里的自然语言要求（灵活，不可控）
  └─ 硬约束：写在代码里的校验 / schema / 超时 / 重试 / 状态机
        ↓
LangChain 的四个职责
  规范输出 · 规划逻辑 · 调用稳定 · 流程可溯
```

## 核心概念

| 概念 | 含义 | 在工程里拿什么兑现 |
| --- | --- | --- |
| 天生随机性 | 同一提示词多次调用，输出可以不同 | 低 temperature、固定 seed（若模型支持）、结构化输出 |
| 软约束 | 写在 prompt 里的要求，如「只输出 JSON」 | 要靠解析器 / schema 校验补成硬约束 |
| 硬约束 | 代码里的强规则：字段必须齐全、状态必须合法 | Pydantic、JSON Schema、`json.loads` + 判字段 |
| 流程管控 | 多步任务的先后、失败、回滚与重试 | 链（Chain）、条件分支、超时重试、日志留痕 |
| 流程可溯 | 每一步调用的入参、出参、耗时都有记录 | 日志、prompt_logger、执行记录 |

## 流程与对比

**同一条要求，软硬两种约束的分量完全不同：**

| 要求 | 软约束写法 | 硬约束写法 |
| --- | --- | --- |
| 输出 JSON | 「请只输出 JSON，不要解释」 | `json.loads(text)`，失败就重试或回退模板 |
| 出 3 道题 | 「请生成 3 道题」 | 解析后断言 `len(questions) == 3`，不等就重试 |
| 不超时 | 无 | `timeout=10`、`max_retries=2` |
| 不跑偏 | 「严格按照题目范围」 | 先把范围写进变量、拼进模板；输出再按字段校验 |

**面试题跑偏的排查顺序**：先看是不是没把范围喂进去（Prompt 的输入变量缺字段）→ 看 temperature 是否太高 → 看有没有格式校验 → 最后才是换模型。

## 常见误区

- **「换个更强的模型就能解决」**：随机性、无记忆、无管控是调用方式的问题，换模型只能缓解表象。
- **「提示词里写严格 JSON 就够了」**：模型仍可能带解释文字或 ```json 围栏，必须 parse + 校验 + 失败重试。
- **「上下文塞得越满越好」**：塞满窗口反而丢重点，还会推高成本；该裁剪、摘要、外置。
- **「所有场景都得上 LangChain」**：一次性脚本、简单翻译摘要，直接调原生 API 更省事。

## 自测（带答案）

1. 提示词为什么会被称为「软约束」？
   答：它是自然语言，模型大概率遵守但不保证；代码不做校验就没法判断它有没有遵守。
2. 举一个「把软约束变成硬约束」的例子。
   答：要求模型只输出 JSON，拿到文本后 `json.loads` 解析、按 schema 校验字段，失败就重试或走回退。
3. 原生调用「裸奔」指的是哪三件事？
   答：没有超时兜底、没有失败重试、没有流程编排与日志。
4. 为什么说「面试题跑偏」不一定是模型差？
   答：常见根因是模板变量没填全、没给约束、没校验输出，属于调用链路的问题。

## 面试题

1. **大模型应用为什么需要框架层层封装？** 答：把提示词、模型调用、记忆、工具、校验、重试、观测串起来，用代码提供硬约束，而不是指望模型自觉。
2. **你怎么保证大模型输出格式稳定？** 答：低 temperature + 结构化输出（schema/函数调用）+ 解析校验 + 失败重试 + 必要时回退确定性模板。
3. **什么场景不值得引入框架？** 答：一次性、单步、无状态、无人值守要求低的调用。
"""

FILES["02-langchain-overview.md"] = r"""# LangChain 是什么：大模型的「管家」，不是大模型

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
"""

FILES["03-five-components.md"] = r"""# 五大核心组件：LLM、Prompt、Memory、Chains、Agent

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
"""

FILES["04-model-parameters.md"] = r"""# 模型参数调优：把输出精度拧在三个旋钮上

## 一句话说清

模型参数分三类——**基础配置、采样生成、请求稳定**；调参不是为了「调出好文采」，而是为了让同一类任务的表现可预期：该稳的稳（低 temperature），该长的够长（max_tokens），该断的能断（timeout）、该重试的能重试（max_retries）。

## 要解决的问题

1. 同一个提示词，为什么有时严谨、有时胡扯？
2. 回答被拦腰截断、重复车轱辘话、长时间不返回，分别调哪个参数？
3. 哪些参数应该显式写死，不能靠默认值？
4. 做结构化抽取这类任务，参数怎么配才稳？

## 知识地图

```
模型参数
├─ 基础配置：model（模型名）、base_url / api_key（接入）、最大上下文
├─ 采样生成：temperature、top_p、max_tokens、presence_penalty、frequency_penalty、stop、seed
└─ 请求稳定：timeout、max_retries、streaming（流式）、stream_usage
```

## 核心概念

| 参数 | 管什么 | 调高的后果 | 调低的后果 | 本项目的值 |
| --- | --- | --- | --- | --- |
| `model` | 用哪个模型 | — | — | `deepseek-chat`（可在 `.env` 改） |
| `temperature` | 采样随机程度（0 最确定，越大越发散） | 更有创意，更易跑偏 | 更稳定、更重复 | 默认 `0.7` |
| `top_p` | 核采样：只在累积概率前 p 的词里选 | 候选更多样 | 更保守 | 未显式设 |
| `max_tokens` | 单次回复输出上限 | 更长，但更慢更贵 | 被截断 | 默认 `1024` |
| `stop` | 遇到指定字符串就停 | — | — | 按需 |
| `timeout` | 单次请求超时秒数 | 等更久 | 网络抖就失败 | 显式设置 |
| `max_retries` | 失败自动重试次数 | 更大可用性 | 出错更快暴露 | 显式设置 |
| `streaming` | 是否流式返回 | 首字快、可打字机 | 一次性拿到 | `True` |

> 「本项目的值」取自后端 `app/core/settings.py`：`deepseek_temperature` 默认 0.7、`deepseek_max_tokens` 默认 1024，都可被 `.env` 里的 `DEEPSEEK_TEMPERATURE` / `DEEPSEEK_MAX_TOKENS` 覆盖；`app/agent/llm.py` 构造 `ChatOpenAI` 时固定 `streaming=True`。

## 流程与对比

**三套典型配置**

| 任务 | temperature | max_tokens | 说明 |
| --- | --- | --- | --- |
| 结构化抽取 / 分类 / 生成 JSON | 0 ~ 0.3 | 按 schema 定，留余量 | 要稳定、可校验，宁可重生 |
| 面试题生成 / 学习计划 | 0.5 ~ 0.8 | 1024+ | 要一点变化，但不能跑偏 |
| 文案润色 / 头脑风暴 | 0.8 ~ 1.0 | 按需 | 要发散 |

**四种症状对表**

| 症状 | 先查参数 | 再查什么 |
| --- | --- | --- |
| 内容重复、车轱辘话 | 调低 `frequency_penalty`（或调低 temperature） | 提示词是否没说「分点、不要重复」 |
| 回答被截断、JSON 不完整 | `max_tokens` 是否太小 | `finish_reason == "length"`；补全上限或让输出更短 |
| 请求超时 | `timeout`、`max_retries` | 网络 / 服务端；流式 vs 非流式的差别 |
| 输出跑偏、答非所问 | temperature 是否太高 | 提示词变量、上下文是否塞太多 |

**结构化输出为什么要低温 + 校验**：temperature=0 也不能保证 JSON 合法，仍要 `json.loads`，失败重试；带 retry 的失败比抛异常给用户好。

## 常见误区

- **依赖默认值**：不同 SDK、不同模型的默认 temperature / max_tokens 不一致，写死在配置里并让 `.env` 可覆盖更稳。
- **以为 temperature=0 就是确定性**：服务端并行计算等因素仍可能带来细微差异；只是「更稳定」。
- **只调 temperature 不设上限**：`max_tokens` 太小会把 JSON 截断，前端报解析错误。
- **把提示词问题当参数问题**：提示词里没给变量、没给规则，怎么调都没用。

## 自测（带答案）

1. temperature 与 top_p 的区别？
   答：temperature 缩放整个概率分布的平滑度；top_p 只在累积概率前 p 的候选里采样。一般只调一个。
2. 回复总被截断先看什么？
   答：先看 `max_tokens` 是否过小、返回的 `finish_reason` 是否为 length。
3. 为什么要把 temperature 放进配置、允许 .env 覆盖？
   答：不同任务对稳定性的要求不同，同一个代码库要能按环境调；也便于实验对比。
4. `streaming=True` 影响的是什么？
   答：返回方式——边生成边推；首字延迟更低，前端可做打字机，不改变生成内容本身。

## 面试题

1. **怎么让模型稳定产出可解析的 JSON？** 答：低 temperature + 明确 schema + 解析校验 + 失败重试（必要时回退模板）。
2. **生产上模型调用怎么防抖？** 答：超时、重试（指数退避）、熔断降级、幂等；把参数写进配置可调。
3. **调参能替代提示词工程吗？** 答：不能。参数只影响采样，不改模型知识；约束和输入仍靠提示词与工程编排。
"""

FILES["05-prompt-template.md"] = r"""# 提示词模板与 LCEL：把「怎么问」写成可复用的代码

## 一句话说清

把提示词从「字符串拼接」升级为**模板 + 占位符 + 消息角色**，再用 LCEL 的 `|` 把「模板 → 模型 → 解析」串成一条可替换、可测试的链。

## 要解决的问题

1. 提示词里要放系统角色、变量数据、历史消息、当前问题，怎么组织不打架？
2. 怎么保证模板缺变量时及时报错，而不是发出去才翻车？
3. 同一段提示词要在多轮对话里带上历史，模板该怎么留位置？
4. LangChain 1.x 里还推荐 `LLMChain` 吗？

## 知识地图

```
ChatPromptTemplate.from_messages([
     ("system",    系统角色 + 规则 + 变量占位),
     MessagesPlaceholder("chat_history"),   ← 历史消息列表
     ("human",     "{input}"),               ← 当前问题
 ])
          │ format_messages / invoke
          ▼
       LLM（ChatModel）
          │
          ▼
   StrOutputParser（取 .content 纯文本）
```

## 核心概念

| 概念 | 作用 |
| --- | --- |
| `PromptTemplate` | 单条文本模板，`{变量}` + `.format(...)` |
| `ChatPromptTemplate` | 多角色消息列表模板（system / human / ai） |
| `MessagesPlaceholder("history")` | 预留一个位置，运行时填入历史消息数组 |
| `StrOutputParser` | 把模型返回的 `AIMessage` 取成纯字符串 |
| `Runnable` | `invoke / stream / batch` 的统一接口，`|` 组合的基础 |
| LCEL | 用 `|` 写链：`prompt | llm | parser` |

## 流程与对比

**老写法（0.x）**

```python
from langchain.prompts import PromptTemplate

template = "请生成 {num} 道 {difficulty} 级别的 Python 面试题。"
prompt = PromptTemplate(template=template, input_variables=["num", "difficulty"])
final_prompt = prompt.format(num=3, difficulty="中等")
```

**新写法（LCEL）**

```python
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.output_parsers import StrOutputParser

prompt = ChatPromptTemplate.from_messages([
    ("system", "你是面试题生成专家，难度 {difficulty}。"),
    MessagesPlaceholder("history"),
    ("human", "{input}"),
])
chain = prompt | llm | StrOutputParser()
text = chain.invoke({"difficulty": "中等", "input": "给我出 3 道题", "history": []})
```

**模板里常见坑：花括号转义。** 如果「系统提示」本身是一段带 JSON 示例的文字，`{` `}` 会被 `ChatPromptTemplate` 当成变量占位符。后端的做法是把 system 文本里的花括号先替换成双花括号（`{` → `{{`）再放进模板（见 `app/agent/prompt_layer.py` 的 `safe_system_prompt`）。

**流式执行**：`chain.stream(inputs)` 逐块返回 `AIMessageChunk`，取 `chunk.content` 拼接即可做打字机。

## 常见误区

- **把整个提示词塞进一条 user 消息**：丢了系统角色，也没法用 MessagesPlaceholder 接历史。
- **变量名写错但不报错**：`invoke` 时缺变量通常会抛 `KeyError`，要在调用前构造字典并测试。
- **模板里数据里带 `{`**：从用户输入/JSON 里来的内容不能直接当模板字符串再渲染。
- **以为 1.x 还要 `LLMChain`**：1.x 推荐 LCEL；`LLMChain` 只在 `langchain-classic` 里。

## 自测（带答案）

1. `ChatPromptTemplate.from_messages` 接受哪些元素？
   答：形如 `(role, template)` 的元组、`MessagesPlaceholder`、以及消息对象。
2. `MessagesPlaceholder` 用在什么时候？
   答：要把 Memory 里的历史消息按原角色插进提示词时。
3. 为什么 system 提示里的 JSON 示例会让模板报错？
   答：`{` `}` 被当成变量占位符；要转义成 `{{` `}}`。
4. `chain = prompt | llm | StrOutputParser()`，`.stream()` 返回什么？
   答：逐块的输出；中间块是 `AIMessageChunk`，经过 parser 后是字符串增量。

## 面试题

1. **提示词模板化带来什么好处？** 答：变量可控、模板可复用、缺参能早报错，也便于 A/B 对比和版本管理。
2. **如何把历史对话放进提示词？** 答：`MessagesPlaceholder` + 在 inputs 里传 `history` 消息列表（或框架的自动历史包装）。
3. **LCEL 相比手写函数串联的优势？** 答：统一的 `invoke/stream/batch` 接口，天然支持流式、异步、批处理，组合即得。
"""

FILES["06-memory-short-long.md"] = r"""# 记忆：短期靠缓冲窗口，长期靠 RAG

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
"""

FILES["07-mini-agent.md"] = r"""# 轻量 AI Agent：五个能力阶段一路叠上去

## 一句话说清

一个能用的「面试题生成助手」不是一步到位，而是**基础对话 → 本地知识库 → 联网搜索 → 对话记忆 → 流式输出**层层叠加出来的——每加一层只解决一个新问题。

## 要解决的问题

1. 只靠提示词生成面试题，为什么总是「大路货」？怎么接上自己的知识？
2. 怎么把「本地知识库 + 联网最新信息」同时喂给模型，还带上对话记忆？
3. 这套流程写成代码到底长什么样？
4. 为什么需要多轮对话记忆，LangChain 怎么管它？

## 知识地图

```
阶段 1 基础对话：   用户输入 → ChatPromptTemplate → ChatOpenAI → 打印
阶段 2 +本地知识库： 把 topics → dict 拼进 system prompt 的 {local_kb}
阶段 3 +联网搜索：   DuckDuckGoSearchRun → 查询串加时间/权威词 → {search_result}
阶段 4 +对话记忆：   ChatMessageHistory + RunnableWithMessageHistory
阶段 5 +流式输出：   ai_with_memory.stream(...) → for chunk: print(end="")
```

## 核心概念

| 概念 | 作用 |
| --- | --- |
| `ChatOpenAI(model=..., temperature=..., streaming=True, max_completion_tokens=...)` | 模型入口，可指向 DeepSeek 的 OpenAI 兼容端点 |
| `ChatPromptTemplate.from_messages([...])` | system / 历史 / human 三段式模板 |
| `MessagesPlaceholder("history")` | 历史消息占位符 |
| `RunnableWithMessageHistory` | 包一层链，让它自动保存/读取会话历史 |
| `session_store` 字典 | 以 session_id 为键，存 `ChatMessageHistory` |
| `conversational-retrieval` 思路 | 先拿问题检索知识，再拼进提示词生成 |
| `stream()` | 逐块产出 `AIMessageChunk`，可做打字机 |

## 流程与对比

**可运行的最小版本（精简自 `10.5 mini_agent/mini_Agent.py`，已去掉密钥）**

```python
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.chat_history import InMemoryChatMessageHistory as ChatMessageHistory
from langchain_core.runnables.history import RunnableWithMessageHistory

llm = ChatOpenAI(model="deepseek-chat", temperature=0.7, streaming=True, max_completion_tokens=100,
                 api_key="用环境变量注入", base_url="https://api.deepseek.com")

prompt = ChatPromptTemplate.from_messages([
    ("system", "你是面试题生成专家，优先用本地知识库：{local_kb}；参考最新信息：{search_result}"),
    MessagesPlaceholder(variable_name="history"),
    ("human", "{user_input}"),
])
chain = prompt | llm

store = {}
def get_session_history(session_id):
    return store.setdefault(session_id, ChatMessageHistory())

ai_with_memory = RunnableWithMessageHistory(
    chain, get_session_history,
    input_messages_key="user_input", history_messages_key="history",
)

config = {"configurable": {"session_id": "interview_user"}}
for chunk in ai_with_memory.stream(
    {"user_input": "给我出 3 道 Python 面试题", "local_kb": local_knowledge, "search_result": info},
    config=config,
):
    print(chunk.content, end="", flush=True)
```

**联网搜索工具的写法**（原始样例）：`DuckDuckGoSearchRun(max_results=2)`，查询串里拼上「2026年 大厂面试题 高频考点 技术官网…排除旧内容」，过滤太短的结果；用 `try/except` 兜底，搜索不可用时不至于整条链崩。

**五阶段能力叠加**

| 阶段 | 加的能力 | 解决 |
| --- | --- | --- |
| 1 | 基础对话 + 提示词模板 | 能把问题问清楚 |
| 2 | 本地知识库 | 减少幻觉、贴合考点 |
| 3 | 联网搜索 | 新增实时考点 |
| 4 | 对话记忆 | 多轮连贯，记得前文 |
| 5 | 流式输出 | 打字机体验，首字更快 |

## 常见误区

- **把 API Key 写进代码**：示例里的 `openai_api_key="sk-..."` 是演示；真实项目放 `.env` / 环境变量，绝不入库。
- **联网搜索结果直接信**：搜索结果是不可信文本，要截断、清洗，并告诉模型「仅供参考」。
- **`RunnableWithMessageHistory` 的 session_id 忘了传**：`config={"configurable": {"session_id": ...}}` 缺了会报错或串会话。
- **认为 1.x 必须用这个包装器**：1.x 更简单的做法是自己从库里取历史、作为 `history` 变量注入模板（见后端的 `build_stream_chain_context`）。

## 自测（带答案）

1. 「本地知识库」在这个最小例子里是怎么接进去的？
   答：把字典 `{知识点: 描述}` 作为 `{local_kb}` 变量填进 system 模板文本里。
2. `RunnableWithMessageHistory` 需要哪两个 key？
   答：`input_messages_key`（用户输入字段名）和 `history_messages_key`（模板里历史占位符的名字）。
3. `stream()` 与 `invoke()` 的区别？
   答：`stream` 逐块产出，可做打字机；`invoke` 等完整结果。
4. 为什么要把搜索做成「失败返回空串」？
   答：外部工具不可控，一处失败不应让整体不可用（降级）。

## 面试题

1. **怎么给聊天机器人加记忆？** 答：存每轮问答，调用时把历史作为消息列表放进 Prompt；工程化用数据库/Redis + 裁剪。
2. **RAG + 搜索 + 记忆三者分别解决什么？** 答：RAG 补私有知识；搜索补时效；记忆补上下文连贯。
3. **流式输出对后端接口有什么要求？** 答：SSE 或 chunked 传输、边生成边 flush、前端按增量拼接渲染；错误要能在流中传递。
"""

for name, content in FILES.items():
    (ROOT / name).write_text(content, encoding="utf-8")
    print(name, len(content.splitlines()), "lines")
