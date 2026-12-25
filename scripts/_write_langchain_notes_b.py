# -*- coding: utf-8 -*-
"""第 7 主题 LangChain 工程化落地：后半部分笔记（08-14 + README）。"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "notes" / "langchain-engineering"
ROOT.mkdir(parents=True, exist_ok=True)

FILES = {}

FILES["08-projectized-agent.md"] = r"""# 从单文件到工程化：Agent 的三层设计

## 一句话说清

单文件 Agent 回答「**能不能跑起来**」，项目化 Agent 回答「**长期稳定跑、方便扩展跑**」——把模型、提示词、记忆拆成三层，再用 FastAPI 把它变成能对外服务的接口。

## 要解决的问题

1. 一个能对话的 `main.py` 已经跑通了，为什么还要拆目录？
2. 模型层、提示词层、记忆层各管什么，边界在哪？
3. 单文件 Agent 的三大痛点是什么？
4. 「项目化之后」和「新概念 Agent Harness」是什么关系？

## 知识地图

```
app/
  llm.py           模型层：创建与管理模型实例（用谁来回答）
  prompt_layer.py  提示词层：模板组装 + 调用链（怎么问）
  memory.py        记忆层：历史对话 + 长上下文检索（带上什么上下文去问）
api/
  main.py          FastAPI 入口：把链暴露成 /chat
data/              知识库原文
chroma_db/         向量库持久化目录
.env               环境变量（API Key）
requirements.txt
```

三层一句话分工：**模型层决定「用谁来回答」，提示词层决定「怎么去问」，记忆层决定「带上什么上下文去问」。**

## 核心概念

| 层 | 文件 | 职责 | 改动时影响面 |
| --- | --- | --- | --- |
| 模型层 | `llm.py` | 统一创建模型实例；多模型适配 | 换模型只改这里 |
| 提示词层 | `prompt_layer.py` | ChatPromptTemplate 组装、LCEL 串链、输出解析 | 改人设/规则/变量只改这里 |
| 记忆层 | `memory.py` | 短期记忆 + 长期记忆（RAG） | 改缓存策略/向量库只改这里 |
| 接入层 | `api/main.py` | FastAPI 路由、请求校验、会话字典 | 接口协议 |

**为什么项目化？（单文件的三个痛点）**

1. **无记忆**：每次对话从零开始，记不住用户信息和业务上下文。
2. **工具调用困难**：要查库、调 API、跑代码时，纯 LLM 接不上外部系统。
3. **状态管理混乱**：多步任务难追踪进度，难处理异常，也难做重试与回滚。

## 流程与对比

**模型层 `llm.py`（资料里的写法）**

```python
from langchain_openai import ChatOpenAI
from langchain_community.chat_models import ChatTongyi
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    OPENAI_API_KEY: str
    DASHSCOPE_API_KEY: str
    class Config:
        env_file = ".env"

settings = Settings()

def get_llm(model_name: str = "gpt-4o"):
    if model_name.startswith("gpt"):
        return ChatOpenAI(model_name, api_key=settings.OPENAI_API_KEY)
    elif model_name.startswith("qwen"):
        return ChatTongyi(model_name, dashscope_api_key=settings.DASHSCOPE_API_KEY)
    raise ValueError(f"Unsupported model: {model_name}")
```

设计模式是**适配器**：把各家异构接口包成同一套调用方式。注意密钥从 `.env` 读，不写死在代码里。

**提示词层 `prompt_layer.py`（LCEL）**

```python
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.output_parsers import StrOutputParser

def build_chat_chain(model_name: str = "gpt-4o"):
    llm = get_llm(model_name)
    prompt = ChatPromptTemplate.from_messages([
        ("system", "你是一个专业的AI助手，回答简洁、准确。"),
        MessagesPlaceholder(variable_name="chat_history"),
        ("human", "{input}"),
    ])
    return prompt | llm | StrOutputParser()
```

**记忆层 `memory.py`**

短期：

```python
from langchain.memory import ConversationBufferMemory, ConversationBufferWindowMemory

def get_short_term_memory(memory_type: str = "buffer", k: int = 5):
    if memory_type == "buffer":
        return ConversationBufferMemory(return_messages=True)
    elif memory_type == "window":
        return ConversationBufferWindowMemory(k=k, return_messages=True)
    raise ValueError(f"不支持的记忆类型: {memory_type}")
```

长期（RAG 入库 + 检索）见《记忆》一篇。

**FastAPI 接入：`main.py`**

```python
from fastapi import FastAPI
from pydantic import BaseModel
from langchain.chains import ConversationalRetrievalChain

app = FastAPI()
sessions = {}       # session_id -> 短期记忆

@app.post("/chat")
async def chat(request: ChatRequest):
    if request.session_id not in sessions:
        sessions[request.session_id] = get_short_term_memory()
    if request.use_knowledge_base:          # 走 RAG 链
        result = rag_chain.invoke({"question": request.user_input})
    else:                                    # 走普通对话链
        result = chat_chain.invoke({"input": request.user_input})
    return {"response": result["answer"]}
```

**工程化的四个收益**：可维护（职责清晰）、可扩展（换模型/加工具只改一层）、可测试（层间低耦合，可单测）、可部署（适配容器化）。

**Agent Harness**：包裹大模型、提供运行环境与支撑的一整套软件基础设施（运行、工具、记忆、沙箱、日志等）。项目化 Agent 就是往这个方向迈的第一步。

## 常见误区

- **`sessions = {}` 直接在内存里**：单体演示可以，多实例/重启就没了；生产要 Redis 或数据库。
- **把 `api_key` 写在 `llm.py` 里**：要 `BaseSettings` + `.env`，`.env` 不入库。
- **三层之间互相 import 成环**：`prompt_layer` 可以调 `llm`，`llm` 不应该反过来依赖 `prompt_layer`。
- **以为项目化就是换个框架**：它是职责边界和可维护性，不是某个库。

## 自测（带答案）

1. 单文件 Agent 的三大痛点？
   答：无记忆、工具调用困难、状态管理混乱。
2. 三层各自的一句话职责？
   答：模型层「用谁回答」、提示词层「怎么问」、记忆层「带上什么上下文去问」。
3. 为什么 `Settings` 用 `BaseSettings` 读 `.env`？
   答：把配置（密钥、模型名）从代码里分离出来，可随环境切换且不入库。
4. 项目化的四个收益？
   答：可维护、可扩展、可测试、可部署。

## 面试题

1. **你怎么设计一个 LLM 应用的分层？** 答：模型接入层、提示词/编排层、记忆层、接口层；每层单一职责，换模型或换向量库只动一层。
2. **FastAPI 里怎么给每个用户隔离开对话？** 答：按 session_id（并绑定 user_id）存历史；不要在全局变量里混所有用户。
3. **什么是 Agent Harness？** 答：跑 Agent 的整套基础设施：模型接入、工具、记忆、沙箱、日志、权限、评测等。
"""

FILES["09-backend-llm-layer.md"] = r"""# 模型层实战：一个工厂函数，把模型供应商收进字典

## 一句话说清

后端 `app/agent/llm.py` 只做三件事：**读配置、建模型、按 provider 分发**——将来接第二个模型厂商，只需往 `_PROVIDER_FACTORIES` 里注册一个构造函数。

## 要解决的问题

1. 业务代码到处 `ChatOpenAI(...)` 会有什么问题？
2. 怎么让「换模型」只改一个地方，还能在没配 Key 时给出明确报错？
3. 哪些参数从 `.env` 来，哪些在工厂里写死？
4. 想接第二家厂商（如通义千问），代码怎么改？

## 知识地图

```
app/core/settings.py     DEEPSEEK_API_KEY / BASE_URL / MODEL / TEMPERATURE / MAX_TOKENS
                                  │ pydantic-settings 读 .env
                                  ▼
app/agent/llm.py   _PROVIDER_FACTORIES = {"deepseek": _build_deepseek_chat}
                                  │ get_chat_model(provider="deepseek")
                                  ▼
                        ChatOpenAI(model, api_key, base_url,
                                   temperature, max_tokens, streaming=True)
```

## 核心概念

| 概念 | 作用 |
| --- | --- |
| `LlmFactory` | `Callable[[], ChatOpenAI]` 类型别名，约定「工厂无参、返回已配置模型」 |
| `_PROVIDER_FACTORIES` | provider 名 → 构造函数的注册表（只有 `deepseek` 一项） |
| `get_chat_model(provider)` | 取工厂；找不到抛 `ValueError(f"Unsupported llm provider: {provider}")` |
| `Settings` | pydantic-settings 从 `.env` 读 `deepseek_*`；`deepseek_api_key` 在流式聊天必填 |
| 缺 Key 检查 | `if not settings.deepseek_api_key: raise RuntimeError("未配置 DEEPSEEK_API_KEY")` |

## 流程与对比

**真实代码（`app/agent/llm.py`）**

```python
from collections.abc import Callable
from langchain_openai import ChatOpenAI
from app.core.settings import settings

LlmFactory = Callable[[], ChatOpenAI]

def _build_deepseek_chat() -> ChatOpenAI:
    if not settings.deepseek_api_key:
        raise RuntimeError("未配置 DEEPSEEK_API_KEY")
    return ChatOpenAI(
        model=settings.deepseek_model,
        api_key=settings.deepseek_api_key,
        base_url=settings.deepseek_base_url,
        temperature=settings.deepseek_temperature,
        max_tokens=settings.deepseek_max_tokens,
        streaming=True,
    )

_PROVIDER_FACTORIES: dict[str, LlmFactory] = {
    "deepseek": _build_deepseek_chat,
}

def get_chat_model(provider: str = "deepseek") -> ChatOpenAI:
    factory = _PROVIDER_FACTORIES.get(provider)
    if not factory:
        raise ValueError(f"Unsupported llm provider: {provider}")
    return factory()
```

**配置默认值（`app/core/settings.py`）**

| 环境变量 | 默认值 |
| --- | --- |
| `DEEPSEEK_BASE_URL` | `https://api.deepseek.com` |
| `DEEPSEEK_MODEL` | `deepseek-chat` |
| `DEEPSEEK_TEMPERATURE` | `0.7` |
| `DEEPSEEK_MAX_TOKENS` | `1024` |
| `DEEPSEEK_API_KEY` | 空（流式聊天必填） |

**加一家厂商要改什么**

1. 在 `_PROVIDER_FACTORIES` 加 `"qwen": _build_qwen_chat`。
2. 在 `_build_qwen_chat` 里用对应类（如 `ChatTongyi`）构造。
3. 上层 `get_chat_model(provider="qwen")` 不变。业务代码不 import 任何厂商 SDK。

## 常见误区

- **把 `api_key` 默认为空字符串就放行**：请求时才 401，错误跑得远；启动或构造时就该抛 `RuntimeError`。
- **工厂函数每次新建实例的代价**：`ChatOpenAI` 本身很轻（HTTP 客户端惰性），不缓存也没问题。
- **把 `streaming=True` 当成永远正确**：非流式场景（批处理、结构化抽取）可用 `False`，按用途定。
- **在 `.env` 写完后直接入库**：`.env` 必须被 `.gitignore` 忽略，仓库只放 `.env.example`。

## 自测（带答案）

1. 为什么用工厂字典，而不是 `if provider == ...` 写一长串？
   答：新增厂商只加一条注册，不改编发逻辑；也便于测试时替换。
2. 没配 `DEEPSEEK_API_KEY` 时在哪一步报错，报什么？
   答：`_build_deepseek_chat()` 里 `RuntimeError("未配置 DEEPSEEK_API_KEY")`。
3. `get_chat_model("openai")` 会怎样？
   答：`ValueError: Unsupported llm provider: openai`。
4. temperature / max_tokens 来自哪里、能改吗？
   答：来自 `settings`（读 `.env`），可改 `DEEPSEEK_TEMPERATURE` / `DEEPSEEK_MAX_TOKENS`。

## 面试题

1. **怎么做到换模型不换业务代码？** 答：统一工厂 + 适配器接口；业务只依赖 `get_chat_model(provider)`。
2. **模型调用层要注意哪些配置安全？** 答：密钥从环境变量/密钥管理读，不出现在日志，不入库。
3. **为什么要尽早校验关键配置？** 答：错误前置，避免请求打出去才失败，也让运维一眼看出缺什么。
"""

FILES["10-backend-prompt-layer.md"] = r"""# 提示词层实战：ChatPromptTemplate、历史注入与花括号转义

## 一句话说清

`app/agent/prompt_layer.py` 的 `build_stream_chain_context` 把「**取历史 → 拼 system → 转义花括号 → 拼模板 → 接模型**」一次性做完，返回「可执行的链 + 该传的 inputs」。

## 要解决的问题

1. 历史消息、系统提示、RAG 上下文、用户问题，进模板的顺序怎么排？
2. 为什么 system 提示里的 JSON 示例会把 `ChatPromptTemplate` 弄崩？
3. 记忆里带的 `SystemMessage` 怎么处理？
4. 1.x 之后不用 `RunnableWithMessageHistory`，历史怎么进链？

## 知识地图

```
build_stream_chain_context(db, user_id, session_id, current_message_id, provider,
                           request_text, system_prompt=None, rag_context="", session_model=None)
   1. MemoryService(db).load_context(...)     → history_messages（可能夹着 SystemMessage）
   2. 抽出 SystemMessage → 合并进 system_prompt 顶部
   3. system_prompt 为 None → 默认兜底人设
   4. safe_system_prompt = system_prompt.replace("{", "{{").replace("}", "}}")
   5. 有 rag_context → request_text = rag_context + "\n\n【用户问题】\n" + request_text
   6. ChatPromptTemplate.from_messages([
          ("system", safe_system_prompt),
          MessagesPlaceholder("history"),
          ("human", "{user_input}"),
      ])
   7. chain = prompt | get_chat_model(provider=provider)
   8. return chain, {"history": history_messages, "user_input": request_text}
```

## 核心概念

| 概念 | 说明 |
| --- | --- |
| `MessagesPlaceholder("history")` | 历史消息占位符（历史可为 HumanMessage / AIMessage / SystemMessage 的列表） |
| `safe_system_prompt` | system 文本里 `{` → `{{`、`}` → `}}`，避免被当成模板变量 |
| `rag_context` | 检索出的参考片段，拼在用户问题之前（`【用户问题】` 分隔） |
| `stream_inputs` | 传给链的字典：`history` 和 `user_input` 两个键 |
| `history_messages` | 来自 MemoryService，不是全局变量 |

## 流程与对比

**关键片段（真实代码，节选自 `app/agent/prompt_layer.py`）**

```python
memory_context = MemoryService(db).load_context(
    user_id=user_id, session_id=session_id,
    before_message_id=current_message_id,
    session_model=session_model, query=request_text,
)
history_messages = memory_context["history_messages"]

# 记忆里带 SystemMessage 的，取出来并合并到 system_prompt
memory_system_prompts = [
    str(message.content).strip()
    for message in history_messages
    if isinstance(message, SystemMessage) and str(message.content).strip()
]
if memory_system_prompts:
    history_messages = [message for message in history_messages if not isinstance(message, SystemMessage)]

if system_prompt is None:
    system_prompt = "你是一个简洁、可靠的单Agent助手。优先直接回答问题，不要包装成 JSON。"

safe_system_prompt = system_prompt.replace("{", "{{").replace("}", "}}")
if rag_context:
    request_text = rag_context + "\n\n【用户问题】\n" + request_text

prompt = ChatPromptTemplate.from_messages([
    ("system", safe_system_prompt),
    MessagesPlaceholder(variable_name="history"),
    ("human", "{user_input}"),
])
chain = prompt | get_chat_model(provider=provider)
stream_inputs = {"history": history_messages, "user_input": request_text}
```

**版本对比：旧的 `RunnableWithMessageHistory`，新的「历史直接进 inputs」**

| | 0.3.x 旧写法 | 1.x 新写法 |
| --- | --- | --- |
| 历史在哪 | 由包装器按 session_id 查 | 调用方（MemoryService）查好传进来 |
| 链长什么样 | `RunnableWithMessageHistory(prompt \| llm, get_session_history, ...)` | `prompt \| llm` 即可 |
| 调用参数 | 还要 `config={"configurable": {"session_id": ...}}` | 只传 `{"history": [...], "user_input": "..."}` |
| 优点 | 框架自动管历史 | 历史读取策略自己掌控，好扩展工作记忆/长期记忆 |

**为什么花括号要转义**：`ChatPromptTemplate` 把 `{name}` 当变量。system_prompt 可能包含 JSON 示例（`{"questions": [...]}`），不转义会在格式化阶段报 `KeyError` 或当缺参数。

## 常见误区

- **忘记转义**：表现是「模板缺变量 `questions`」之类，查半天才发现是提示词里的 JSON。
- **把用户问题拼成 `request_text + rag_context`**：顺序反了会让模型先看问题后看材料；这份代码是「先材料、后问题」。
- **历史里的 SystemMessage 留在 history 里**：和顶部 system 重复甚至冲突；这份代码把它提到顶部合并。
- **遗漏 `input_messages_key` 约定**：用回旧包装器时 `input_messages_key` / `history_messages_key` 要和模板变量对上。

## 自测（带答案）

1. `safe_system_prompt` 是怎么算出来的？为什么？
   答：把 `{` 和 `}` 替换为 `{{` `}}`；防止 system 文本里的花括号被模板引擎当变量。
2. `rag_context` 拼到哪里？
   答：拼在 `request_text` 最前面，用 `\n\n【用户问题】\n` 与原始问题隔开。
3. 新写法里，历史从哪来？
   答：`MemoryService(db).load_context(...)` 返回的 `history_messages`，作为 `history` 键传进 `stream_inputs`。
4. 模板的三段消息分别是什么？
   答：`("system", safe_system_prompt)`、`MessagesPlaceholder("history")`、`("human", "{user_input}")`。

## 面试题

1. **系统提示里的 JSON 示例为什么会破坏模板？你怎么处理？** 答：花括号被识别为变量；预先转义成双花括号，或用独立变量注入。
2. **记忆、RAG、原始问题三者如何组织进提示词？** 答：规则放 system（含记忆里的系统提示），历史放 MessagesPlaceholder，RAG 材料拼在问题前，问题放 human。
3. **为什么 1.x 推荐把历史显式注入？** 答：链路更纯、更可控，能按需裁剪/摘要/加长期记忆，不把策略绑死在包装器上。
"""

FILES["11-backend-memory-service.md"] = r"""# 记忆层实战：三层记忆与一个统一入口

## 一句话说清

后端把「记什么」拆成三层——**InstantMemory（短期，查库）/ WorkingMemory（工作，Redis）/ LongTermMemory（长期，画像）**——由 `MemoryService.load_context()` 统一组装成 `history_messages` 交给提示词层。

## 要解决的问题

1. 每轮对话都要重新查全量历史吗？历史太长怎么办？
2. Redis 挂了，记忆还能用吗？
3. 「工作记忆」「滚动摘要」是什么，什么时候触发？
4. 三层记忆由谁先谁后，怎么合并？

## 知识地图

```
MemoryService(db)
  ├─ InstantMemory(db)     短期：MySQL 当前会话最近问答 → LangChain 消息列表
  │                           _fit_char_budget 按字符预算裁剪（MAX_HISTORY_CHARS = 8000）
  ├─ WorkingMemory(redis, ttl)  工作：Redis hash  memory:working:{user_id}:{session_id}
  │                              raw（最近 MESSAGES_TO_KEEP_IN_RAW = 6 条）+ summary（≤500 字）
  │                              超预算 → quick_summarize 滚动摘要
  └─ LongTermMemory(db)    长期：用户画像 / 长期记忆（异步更新）
        │
  load_context(user_id, session_id, before_message_id,
               session_model=None, query="", agent_role="general_assistant",
               enable_long_term=None, profile_limit=6) -> dict {history_messages, ...}
```

## 核心概念

| 概念 | 说明 |
| --- | --- |
| InstantMemory | 短期记忆：从 MySQL 读当前会话最近问答，转成 LangChain 消息 |
| WorkingMemory | 工作记忆：Redis 里的 `{raw, summary}`，支持任务恢复、压缩 token |
| LongTermMemory | 长期记忆：用户画像等；`submit_profile_update_async` 后台异步更新 |
| 字符预算 | `MAX_HISTORY_CHARS = 8000`：最终进 Prompt 的历史字符上限 |
| 保留条数 | `MESSAGES_TO_KEEP_IN_RAW = 6`：工作记忆保留的最近消息数 |
| 摘要上限 | `MAX_SUMMARY_CHARS = 500`：滚动摘要最大字符 |
| TTL | Redis 键过期时间；每次 `get` 命中会 `expire` 续期 |
| 统一入口 | `MemoryService.load_context()`：调用方只问它要 `history_messages` |

## 流程与对比

**短期读取（InstantMemory）**

```python
# 读取 → 转换成 LangChain 消息；按字符预算从最老成对裁剪（保证 user/assistant 不错位）
class InstantMemory:
    def __init__(self, db): ...
    def load(self, user_id, session_id, before_message_id): ...
    def _fit_char_budget(self, rows_desc): ...
```

**工作记忆（WorkingMemory）**

```python
key = f"memory:working:{user_id}:{session_id}"
{"raw": [ {"role": "user"/"assistant", "content": "..."} ... ], "summary": "..."}
```

- `get()`：Redis 不可用或数据坏了 → 返回 `{"raw": [], "summary": ""}`（**降级不报错**）。
- `append_turn()`：追加一轮；当 `raw` 超出字符预算 → 把旧消息交给 `quick_summarize` 合并进 `summary`，只保留最近的消息。
- `quick_summarize()`：调 `get_chat_model("deepseek")`，提示词要求「合并为一句 500 字以内中文摘要，保留任务主题与关键信息，只输出摘要」。
- `clear()`：任务完成或切换话题时主动清。

**三层怎么合起来**

| 层 | 存储 | 作用 | 失效兜底 |
| --- | --- | --- | --- |
| 短期 | MySQL 会话消息 | 保住当前会话的最近上下文 | 正常读库 |
| 工作 | Redis（TTL） | 任务恢复 + 摘要压缩 | 返回空结构 |
| 长期 | 数据库画像 | 跨会话的记忆 | 异步、可关 `enable_long_term` |

**裁剪的两次机会**：数据库候选集级的 `_fit_char_budget`（先裁）→ prompt 级的 `clip_messages_by_chars`（从最老成对裁，保证 user/assistant 成对）。

## 常见误区

- **Redis 挂了就整体 500**：这份代码明确「Redis 不可用返回空结构」，记忆只是增强不是唯一依赖。
- **「摘要越滚越长」**：`MAX_SUMMARY_CHARS = 500` 把上界钉死，否则每次合一句会越滚越大。
- **把历史永远存内存**：进程重启就没了；落到 MySQL/Redis 才支持多实例。
- **WorkingMemory 永不清理**：有 TTL，也要在任务完成/切换话题时 `clear`，否则同一个会话的旧任务会污染新任务。

## 自测（带答案）

1. 三层记忆分别存在哪？
   答：短期 MySQL（会话消息）、工作 Redis、长期 数据库画像。
2. `WorkingMemory.get()` 在 Redis 不可用时返回什么？
   答：`{"raw": [], "summary": ""}`，不抛异常。
3. 滚动摘要的触发条件与上限？
   答：raw 内容超出字符预算时触发；摘要 ≤ `MAX_SUMMARY_CHARS = 500` 字符。
4. `MAX_HISTORY_CHARS = 8000` 限制的是什么？
   答：最终进入 Prompt 的短期历史字符预算。

## 面试题

1. **多轮对话的历史会无限增长，怎么控制？** 答：窗口裁剪 + 字符预算 + 滚动摘要（旧轮压成摘要）；三层分工。
2. **记忆系统怎么做到可降级？** 答：Redis 访问包 try/except 返回空结构；记忆缺失时退化为无记忆对话。
3. **为什么用户画像要异步更新？** 答：画像抽取要调模型，慢且非关键路径，异步不阻塞响应。
"""

FILES["12-stream-sse.md"] = r"""# 流式对话全链路：SSE 事件与「无论如何都回写」

## 一句话说清

流式不是「一次性返回改成分批打印」那么简单：**后端得跑一个事件流（start → delta… → done / error），前端边收边拼；而且无论成功还是中途出错，已生成的文本都必须回写数据库。**

## 要解决的问题

1. 流式接口返回的到底是什么？一条消息怎么变成多块？
2. 一次流式对话有哪些事件类型，各自携带什么字段？
3. 生成中途出错，用户已经看到半截，数据库存什么？
4. 流式下怎样把「历史记忆」继续接上？

## 知识地图

```
前端发起请求
   → 后端鉴权 / 参数校验
   → 先把这次提问落库（占位行，拿到 message_id）
   → 取历史（MemoryService）→ 拼链（prompt | llm）
   → StreamingResponse(event_generator(), media_type="text/event-stream")

事件流：
  data: {"type": "start", "message_id": 123}
  data: {"type": "delta", "text": "先看"}
  data: {"type": "delta", "text": "第一步…"}
  ...
  data: {"type": "done", "response_text": "…", "sources": [...]}
  （异常）data: {"type": "error", "message": "..."}
   finally: 把已累计的 response_text 回写该行；成功则追加工作记忆 + 提交画像异步更新

前端：解析 SSE → 追加到当前气泡 → Markdown 渲染（缓存）→ 自动滚动
```

## 核心概念

| 概念 | 说明 |
| --- | --- |
| SSE | Server-Sent Events：HTTP 长连接，服务端以 `data: {...}\n\n` 推送文本事件 |
| `StreamingResponse` | FastAPI 的流式响应类；`media_type="text/event-stream"` |
| `AIMessageChunk` | LangChain 流式返回的增量块，`.content` 是本次新增文本 |
| `_sse_data(payload)` | 把 dict 序列化成一行 SSE 数据帧 |
| 事件四件套 | `start`（message_id）、`delta`（text）、`done`（response_text, sources）、`error`（message） |
| `finally` 回写 | 无论成功失败，占位行最终都写完整结果 |

## 流程与对比

**生成器的骨架（真实代码节选，`app/services/stream_chat_service.py`）**

```python
def event_generator():
    response_text = ""
    error_message = ""
    yield _sse_data({"type": "start", "message_id": row.id})
    try:
        for chunk in chain_with_memory.stream(stream_inputs):
            delta = StreamChatService._extract_text_delta(chunk)
            if not delta:
                continue
            response_text += delta
            yield _sse_data({"type": "delta", "text": delta})
    except Exception as exc:
        error_message = str(exc)
        main_logger.exception("stream_chat failed", exc_info=exc)
    finally:
        row.response_text = response_text
        row.reference_sources = source_refs
        db.add(row); db.commit()
        if response_text and not error_message:
            MemoryService(db).working.append_turn(
                user_id=user_id, session_id=session_id,
                user_msg=request_text, ai_msg=response_text,
            )
            LongTermMemory.submit_profile_update_async(user_id, request_text, profile_context)

    if error_message:
        yield _sse_data({"type": "error", "message": error_message})
    else:
        yield _sse_data({"type": "done", "response_text": response_text, "sources": sources})
```

**流式 vs 非流式**

| 维度 | 非流式 `invoke` | 流式 `stream` |
| --- | --- | --- |
| 首字延迟 | 等全部生成完才看到 | 立刻有字（SSE） |
| 用户体验 | 久等 | 打字机，知道还在生成 |
| 错误处理 | 抛异常 | 异常在流中传递（error 事件） |
| 最终落库 | 拿到完整结果写 | **增量累加，finally 写** |

**历史在流式里怎么接上**：`build_stream_chain_context` 返回 `(chain, stream_inputs)`；stream_inputs 已含 `history`。旧写法还要 `config={"configurable": {"session_id": ...}}`，新写法不需要。

**为什么要「占位行」**：先落库拿到 `message_id`，`start` 事件才能把它告诉前端；前端据此把流式气泡和消息 id 对应，刷新后还能读到。

## 常见误区

- **只有 `if response_text and not error_message:` 才落库**：生成一半失败也要把已有内容写入，否则用户看到的和库里不一致。
- **`delta` 用 `str(chunk)`**：会把元数据一起拼进去；应是 `chunk.content`（`_extract_text_delta` 负责处理 chunk 的形态差异）。
- **在生成器里用同步阻塞的 `time.sleep`**：会卡住整个事件循环，应让下游异步或分线程。
- **忘记 `media_type="text/event-stream"`**：浏览器不会按 SSE 解析。

## 自测（带答案）

1. 一条流式回答可能收到哪些 type 的事件？
   答：`start`、`delta`、`done`、`error`。
2. 为什么要在 `finally` 里回写？
   答：成功、出错、客户端断开都要保证数据库与已展示内容一致。
3. `done` 事件里除了文本还有什么？
   答：`sources`（知识库引用来源），前端可渲染出处。
4. 流式时前端怎么知道这条气泡对应哪条记录？
   答：`start` 事件带 `message_id`。

## 面试题

1. **SSE 和 WebSocket 的区别，流式对话为什么常用 SSE？** 答：SSE 是单向服务端推送、走普通 HTTP、自动重连，正好匹配「一问一答持续输出」；WebSocket 双向、更重。
2. **流式接口半路断线怎么办？** 答：把已生成内容落库，UI 给出重试；重试时防止重复消息（请求 id / 幂等）。
3. **如何避免流式把服务端拖死？** 答：设置生成超时与最大 token，限制并发，及时关闭连接，日志记录耗时与首字延迟。
"""

FILES["13-markdown-rendering.md"] = r"""# AI 对话里的 Markdown 渲染：MarkdownIt 管结构，Prism 管高亮

## 一句话说清

模型的输出是 Markdown 文本，要变成能看的 HTML：**MarkdownIt 解析结构（段落、列表、表格），Prism 给代码上色；再加一层缓存，让流式更新时不重复解析几十条旧消息。**

## 要解决的问题

1. 大模型返回的 Markdown 怎么安全地变成网页 HTML？
2. 代码块高亮为什么会出现「一刷新就红屏」的崩溃风险，怎么兜底？
3. 流式输出时每条消息都在变，每次都重新解析会不会卡？
4. `html: true` 打开后有没有 XSS 风险？

## 知识地图

```
messages（text: markdown）
   └ MessageBubble：computed → renderMarkdownCached(text, message.id)
                              │
                    md = new MarkdownIt({ html, linkify, typographer, breaks, highlight })
                              │
                     代码块 → Prism.highlight(str, grammar, lang)
                                ├─ 成功 → <pre class="code-block" data-lang><code>…</code></pre>
                                └─ 失败 → md.utils.escapeHtml(str) 降级（绝不抛异常）
                              │
                     htmlCache: Map<key, html>，超过 MAX_CACHE=200 删最早插入的
                              │
                     v-html="markdownHtml"（.markdown-body 全局样式）
```

## 核心概念

| 概念 | 说明 |
| --- | --- |
| MarkdownIt | Markdown → HTML 解析器；可配置规则、自定义渲染函数 |
| Prism | 语法高亮库；按语言导入语法包（`prism-python` 等） |
| `highlight(str, lang)` 选项 | 自定义代码块高亮，返回 HTML 字符串 |
| `fence` 渲染规则 | 代码块渲染入口，可重写以统一包裹结构 |
| `escapeHtml` | 把 `< > &` 转义成实体，防 XSS |
| `MAX_CACHE = 200` | 渲染结果缓存条数上限（FIFO 淘汰） |
| `renderMarkdownCached(text, cacheKey?)` | 带缓存的渲染入口；key = `cacheKey::text` 或纯 text |

## 流程与对比

**真实实现（`agent-frontend-project/src/utils/markdownUtil.ts`）**

```ts
const md = new MarkdownIt({
  html: true, xhtmlOut: false, breaks: true, langPrefix: 'language-',
  linkify: true, typographer: true,
  highlight(str, lang) {
    const language = lang && Prism.languages[lang] ? lang : 'plaintext'
    try {
      const grammar = Prism.languages[language]
      if (!grammar) throw new Error('未找到对应的 Prism 语法高亮支持')
      const html = Prism.highlight(str, grammar as Prism.Grammar, language)
      return `<pre class="code-block" data-lang="${language}"><code class="language-${language}">${html}</code></pre>`
    } catch {
      const html = md.utils.escapeHtml(str)
      return `<pre class="code-block" data-lang="plaintext"><code class="language-plaintext">${html}</code></pre>`
    }
  }
})
```

```ts
const MAX_CACHE = 200
const htmlCache = new Map<string, string>()
export function renderMarkdownCached(text: string, cacheKey?: string): string {
  if (!text) return ''
  const key = cacheKey ? `${cacheKey}::${text}` : text
  const hit = htmlCache.get(key); if (hit !== undefined) return hit
  const html = md.render(text); htmlCache.set(key, html)
  if (htmlCache.size > MAX_CACHE) { const k = htmlCache.keys().next().value; if (k) htmlCache.delete(k) }
  return html
}
```

`MessageBubble.vue` 里：`const markdownHtml = computed(() => renderMarkdownCached(props.message.text, props.message.id))`，模板里 `<div class="markdown-body" v-html="markdownHtml" />`。

**为什么这么设计**

| 决策 | 理由 |
| --- | --- |
| 按需导入 `prismjs/components/prism-*` + 主题 css | 少打包体积；语言不认识时回退 plaintext |
| `try/catch` 包住高亮 | 语法包缺失或高亮失败不能拖垮整条消息 |
| 缓存以「message.id + 全文」为 key | 流式更新时最后一条每次都变（未命中），旧消息重复渲染命中缓存 |
| `MAX_CACHE=200` + FIFO | 防 Map 无限涨；Map 插入顺序天然是队列 |
| 渲染在 `computed` 里 | text 变了才重算 |

## 常见误区

- **用 `v-html` 却没考虑内容来自模型**：模型输出（或它抓来的网页）可能带 `<script>`、`onerror=`、`javascript:` 链接。`html: true` 还会放行原始 HTML。真实产品应关闭 `html` 或渲染前过 DOMPurify。
- **高亮失败直接抛**：Uncaught 会让整个 Vue 组件渲染报错（最坏白屏）；一定要 try/catch 降级。
- **无缓存，每条消息每次依赖变化都重解析**：长对话/长文本会卡。
- **把 `breaks: true` 当默认**：它把单个换行变 `<br>`，对聊天文本友好，但严格 Markdown 语义不同。

## 自测（带答案）

1. MarkdownIt 和 Prism 各自负责什么？
   答：MarkdownIt 把 Markdown 解析成 HTML 结构；Prism 给代码块加高亮标签。
2. 高亮失败时回退到什么？
   答：`md.utils.escapeHtml(str)`，包进 plaintext 代码块。
3. 缓存 key 是怎么构成的，为什么带上 message.id？
   答：`id::text`；同一个 id 的文本变了 key 就变，旧消息内容未变则复用缓存。
4. `html: true` 有什么风险？
   答：允许把原始 HTML 插进渲染结果，配合 v-html 会有 XSS 面；要消毒或关闭。

## 面试题

1. **流式 Markdown 渲染怎么做性能优化？** 答：只重渲染变化的那条（computed + key 含 id 和文本）；旧消息走缓存；缓存放内存并限容。
2. **Markdown 渲染如何防 XSS？** 答：转义代码块、对最终 HTML 做白名单消毒（DOMPurify），或禁用原始 HTML。
3. **为什么把渲染封装成 tool 层而不是写在组件里？** 答：单一职责、跨组件复用、便于单测与替换渲染库。
"""

FILES["14-summary.md"] = r"""# LangChain 工程化落地 · 总结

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
"""

FILES["README.md"] = r"""# LangChain 工程化落地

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
"""

for name, content in FILES.items():
    (ROOT / name).write_text(content, encoding="utf-8")
    print(name, len(content.splitlines()), "lines")
