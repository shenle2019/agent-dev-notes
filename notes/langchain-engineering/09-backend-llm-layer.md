# 模型层实战：一个工厂函数，把模型供应商收进字典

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
