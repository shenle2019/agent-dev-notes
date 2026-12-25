# 从单文件到工程化：Agent 的三层设计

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
