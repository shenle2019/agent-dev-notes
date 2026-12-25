# 提示词层实战：ChatPromptTemplate、历史注入与花括号转义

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
