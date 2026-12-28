# 个性化提示词怎么接到聊天链路：从画像到 system prompt

## 一句话说清

流式聊天里，只有调用方带了 `agent_name` 和 `scene`，才会去走 `build_personalized_prompt`；没有就走默认兜底提示词。拼好的提示词还要经过花括号转义、叠加记忆里的系统提示和 RAG 规则，才进入 `ChatPromptTemplate`。

## 要解决的问题

1. `build_personalized_prompt` 到底被谁调用、什么时候调？
2. 普通聊天没有 agent，也用模板吗？
3. 提示词里本身有 `{` `}`（比如 JSON 示例），LangChain 模板会不会炸？
4. 记忆和 RAG 检索出来的东西，怎么和个性化提示词合在一起？
5. 这条链路的完整顺序是什么？

## 知识地图

```
POST /sessions/{id}/stream-chat   （stream_chat_service）
  ├─ 预写占位 ChatMessage，拿 row.id
  ├─ if agent_name and scene:
  │      system_prompt = build_personalized_prompt(db, user_id, agent_name, scene)
  │         get_profile_dict → validate_user_info → format_profile_for_injection
  │         → get_full_prompt（公共+私有）→ inject_user_info_to_template
  │         → log_personalized_prompt_generated
  │   else: system_prompt = None（走默认兜底）
  ├─ 可选 RAG：build_rag_system_prompt(system_prompt, retrieved_text) 追加资料使用规则
  └─ build_stream_chain_context(...)
         MemoryService.load_context → 历史消息
         memory 里的 SystemMessage → 合并进 system_prompt
         system_prompt 的 { } → 转义成 {{ }}
         ChatPromptTemplate(system + history 占位 + {user_input}) | llm
```

## 核心概念

| 概念 | 说明 |
| --- | --- |
| `agent_name` / `scene` | 走个性化模板的开关：两个都有才查模板 |
| `system_prompt = None` | 没有 agent 时的默认路径，由 `build_stream_chain_context` 用兜底提示词 |
| `build_personalized_prompt` | 组合入口：画像 → 校验 → 格式化 → 取模板 → 注入 |
| `log_personalized_prompt_generated` | 把最终提示词打到控制台（`prompt_logger.py`，目前只 print） |
| 花括号转义 | `system_prompt.replace("{", "{{").replace("}", "}}")`，防止被 `ChatPromptTemplate` 误当变量 |
| `memory_system_prompts` | 记忆里带回来的 `SystemMessage` 文本，合并进 system_prompt 后从历史列表移除 |

## 流程与对比

**真实调用顺序（`stream_chat_service.py` 55–110 行）：**

1. 预写一条占位 `ChatMessage`（`status=0`），拿到 `row.id` 供记忆截断用；
2. `if agent_name and scene:` → `build_personalized_prompt(...)`；否则 `system_prompt = None`；
3. 若命中知识问询意图 → 检索片段 → `build_rag_system_prompt(system_prompt, retrieved_text)` 追加「参考资料使用规则」；
4. `log_chain_ready(user_id, session_id, agent_name, scene, provider, len(system_prompt))`；
5. `build_stream_chain_context(db, user_id, session_id, current_message_id=row.id, provider, request_text, system_prompt, rag_context, session_model)`。

**`build_stream_chain_context` 里对 system_prompt 做的事（`prompt_layer.py` 35–133 行）：**

```python
memory_context = MemoryService(db).load_context(...)
history_messages = memory_context["history_messages"]
memory_system_prompts = [str(m.content).strip() for m in history_messages if isinstance(m, SystemMessage) and ...]
if memory_system_prompts:
    system_prompt = "\n\n".join([system_prompt, *memory_system_prompts])
safe_system_prompt = system_prompt.replace("{", "{{").replace("}", "}}")
prompt = ChatPromptTemplate.from_messages([
    ("system", safe_system_prompt),
    MessagesPlaceholder(variable_name="history"),
    ("human", "{user_input}"),
])
```

**两条路径的区别：**

| | 带 agent_name + scene | 不带 |
| --- | --- | --- |
| 是否查模板 | 是（个性化提示词） | 否 |
| system_prompt | 公共 + 私有 + 注入后的文本 | `None` → 默认「你是简洁可靠的助手…」 |
| RAG 规则 | 命中意图时追加 | 同样可以追加 |

## 常见误区

- **以为每条聊天消息都会查模板**：只有 stream_chat 收到 `agent_name` 与 `scene` 时才走 `build_personalized_prompt`。
- **不转义就拼进 ChatPromptTemplate**：提示词里的 JSON 示例 `{"score": 0}` 会被当成模板变量 `score`，抛 KeyError 或错位。
- **以为记忆只能给历史消息**：`load_context` 的 `history_messages` 里夹带的 `SystemMessage` 会被挑出来合并进 system_prompt，再从历史里剔除。
- **把日志当持久化**：`prompt_logger.py` 只是 `print`，不落库、没 session_id——想追踪还需要真正写日志表。
- **调换顺序**：个性化提示词先经过校验/格式化再注入；RAG 规则在注入之后才追加。

## 自测（带答案）

1. 什么条件下才会走 build_personalized_prompt？
   答：`stream_chat_service` 收到 `agent_name` 与 `scene` 两个参数都非空时。
2. 没有 agent 时 system_prompt 是什么？
   答：None，由 `build_stream_chain_context` 用默认兜底提示词（「你是一个简洁、可靠的单Agent助手…」）。
3. 为什么要把 system_prompt 的花括号转义？
   答：ChatPromptTemplate 会把 `{…}` 当作模板变量去取值，提示词里的 JSON 示例会被误解析甚至报错。转义成 `{{`/`}}` 后按字面量输出。
4. 历史里的 SystemMessage 去哪了？
   答：被挑出来合并到 system_prompt（用空行连接）之后，从 history_messages 里被剔除。
5. 「个性化提示词已生成」的日志写到哪了？
   答：`prompt_logger.log_personalized_prompt_generated` 只是 print 到控制台，并未写库。

## 面试题

1. **用户画像做的个性化提示词，在聊天链路哪一步接进去？**
   答：在构建 system_prompt 这一步：`stream_chat_service` 里拿到 agent_name/scene 后调 `build_personalized_prompt` 得到提示词，再传进 `build_stream_chain_context` 当 system 消息；之后照常叠加记忆系统提示与 RAG 规则。
2. **「提示词模板里含 JSON」为什么会报错？怎么解决？**
   答：`ChatPromptTemplate` 把 `{` `}` 当变量占位。解决办法是在把它塞进模板前把花括号转义为 `{{` `}}`，或者用 `MessagesPlaceholder` 传已构造好的消息。
3. **普通闲聊和「面试主考官」两种请求，链路有什么不同？**
   答：闲聊不带 agent_name/scene → system_prompt=None 用默认提示词；面试主考官带 agent+scene → 查模板、注入画像、个性化提示词再进链路。
