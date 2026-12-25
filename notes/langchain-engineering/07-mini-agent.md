# 轻量 AI Agent：五个能力阶段一路叠上去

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
