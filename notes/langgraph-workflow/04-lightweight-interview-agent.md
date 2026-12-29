# 实战：轻量版「面试出题」智能体（workFlow.py 逐段拆）

## 一句话说清

两个节点、两条条件边就能实现「信息没齐先追问，齐了再出三道面试题」：`collect_info` 负责追问与填槽，`generate_question` 负责出题并清空槽位，`MessagesState` 加 `MemorySaver` 让同一 `thread_id` 的每一轮都记得前文。

## 要解决的问题

1. 「先问清岗位、技术栈、难度，再出题」为什么适合用图，而不是塞进一段长提示词？
2. 只有两个节点，怎么实现「追问 → 补全 → 出题 → 回到起点」的循环？
3. 同一个 `router` 为什么挂在 `START` 和 `collect_info` 两处？两处的映射表为什么不一样？
4. 多轮追问的上下文存在哪里？换一个 `thread_id` 为什么会失忆？
5. 出完题为什么要把岗位等字段清空？

## 知识地图

```
START ──router──┬── exit / quit ───────────────► END
                ├── 没有 position ──► collect_info
                └── 有 position ────► generate_question
                                        │
collect_info ──router──┬── 解析出 JSON（信息齐）──► generate_question ──► END
                       └── 没解析出（还在追问）──► END（等下一轮用户输入）
```

## 核心概念

| 概念 | 代码里的样子 | 作用 |
| --- | --- | --- |
| `State` | `class State(MessagesState): position / tech_stack / difficulty` | 自带 `messages`，只加三个业务槽位 |
| `MessagesState` | `from langgraph.graph import MessagesState` | 带消息列表与追加 reducer 的状态基类 |
| `MemorySaver` | `builder.compile(checkpointer=MemorySaver())` | 进程内 checkpointer，按 `thread_id` 存每轮状态快照 |
| `thread_id` | `cfg = {"configurable": {"thread_id": str(uuid.uuid4())}}` | 一次会话的身份证，整个 `while` 复用 |
| 条件边 | `add_conditional_edges(START, router, base_map)` | 由 `router` 的返回值决定下一跳 |
| 路由函数 | `def router(state) -> Literal["collect_info", "generate_question", "__end__"]` | 只读 state，返回下一个节点名 |
| `JsonOutputParser` | `json_parser.parse(raw)` | 把模型输出的 JSON 文本转 dict |
| `MessagesPlaceholder` | `ChatPromptTemplate.from_messages([("system", ...), MessagesPlaceholder("messages")])` | 把历史消息塞进提示词 |

## 流程与对比

### 1. 依赖与模型

```python
# 注释里的版本：langgraph 1.2.7；langchain 1.3.4
from typing import List, Literal
from langchain_core.messages import HumanMessage, AIMessage
from langchain_core.output_parsers import JsonOutputParser
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, START, END, MessagesState
from langgraph.checkpoint.memory import MemorySaver

llm = ChatOpenAI(base_url="https://api.deepseek.com", api_key="LLM 模型 key",
                 model="deepseek-v4-flash", temperature=0.3, streaming=True)
json_parser = JsonOutputParser()
```

### 2. 两段系统提示词把「协议」说死

| 提示词 | 要求 |
| --- | --- |
| `COLLECT_SYS_PROMPT` | 收集三项信息：position 岗位、tech_stack 技术栈、difficulty 难度；① 缺失项**一次性全部追问**；② 信息齐全**只输出纯 JSON** `{"position":"xxx","tech_stack":"xxx","difficulty":"xxx"}`；③ 信息不全**只提问，不输出 JSON** |
| `GEN_SYS_PROMPT` | 根据岗位、技术栈、难度生成 **3 道**面试题，用 `1.2.3.` 序号；无技术栈默认**通用**、无难度默认**中等** |

> 提示词就是接口契约：JSON 的键名和 `State` 字段同名（`position` / `tech_stack` / `difficulty`），后面才能 `data.get("position")` 直接填槽。

### 3. State：消息历史 + 三个业务槽位

```python
class State(MessagesState):   # messages 自带来（带追加 reducer）
    position: str
    tech_stack: str
    difficulty: str
```

`MessagesState` 已经带好了 `messages: Annotated[list, add_messages]`，所以这里只声明三个业务字段。继承它，是为了让每个节点都能读到完整的多轮对话。

### 4. 两个通用小工具

**`llm_call(sys_prompt, msgs=None, user_text=None)`**

```python
msg_list = msgs.copy() if msgs else []
if user_text and user_text.strip():
    msg_list.append(HumanMessage(content=user_text))
chain = ChatPromptTemplate.from_messages(
    [("system", sys_prompt), MessagesPlaceholder("messages")]
) | llm
full_text = ""
for chunk in chain.stream({"messages": msg_list}):
    piece = chunk.content
    if piece:
        print(piece, end="", flush=True)
        full_text += piece
print()
return full_text.strip()
```

- 用 `stream` 边打印边把 chunk 拼进 `full_text`（只 print 不累加就丢文本）。
- `msgs.copy()` 先复制再 append，不污染传进来的状态里的列表。
- `MessagesPlaceholder("messages")` 要求 dict 里一定有 `messages` 键；`user_text` 那种不带历史的调用，必须自己先放一条 `HumanMessage`。

**`safe_parse(raw)` 与 `get_last_human(state)`**

```python
def safe_parse(raw):
    try:
        return json_parser.parse(raw)
    except Exception:
        return None

def get_last_human(state):
    for m in reversed(state.get("messages", [])):
        if isinstance(m, HumanMessage):
            return m.content
    return ""
```

用「能不能解析出 JSON」判断这一轮是「还在追问」还是「信息齐了」。

### 5. 节点 `collect_info`：追问 或 填槽

```python
def collect_info(state):
    ai_txt = llm_call(COLLECT_SYS_PROMPT, msgs=state["messages"])
    data = safe_parse(ai_txt)
    if not data:
        return {"messages": [AIMessage(content=ai_txt)]}
    return {
        "position": data.get("position") or state.get("position", ""),
        "tech_stack": data.get("tech_stack") or state.get("tech_stack", "通用"),
        "difficulty": data.get("difficulty") or state.get("difficulty", "中等"),
    }
```

- 解析失败（模型在追问）→ 只把 `AIMessage` 写回 `messages`，下一轮模型还能看到自己问了什么。
- 解析成功 → 只写三个字段，**不**把那段 JSON 当 AI 消息追加进 messages。
- 缺省兜底：没给 tech_stack 填「通用」，没给 difficulty 填「中等」。

### 6. 节点 `generate_question`：出题 + 清槽

```python
def generate_question(state):
    user_prompt = f"岗位：{state.get('position','')},技术栈：{state.get('tech_stack','通用')},难度：{state.get('difficulty','中等')}"
    ai_txt = llm_call(GEN_SYS_PROMPT, user_text=user_prompt)
    return {
        "position": "", "tech_stack": "通用", "difficulty": "中等",
        "messages": [AIMessage(content=ai_txt)],
    }
```

- 出题时不传 `state["messages"]`，只传拼好的 `user_prompt` —— 出题不需要追问过程。
- **把 `position` 清空**：下一轮 `router` 看到「没有 position」又走 `collect_info`，可以开始新一轮。
- `tech_stack`、`difficulty` 也重置回默认，避免上一轮的值污染下一轮。

### 7. `router` 与两条条件边：把循环「画」出来

```python
def router(state) -> Literal["collect_info", "generate_question", "__end__"]:
    txt = get_last_human(state).lower()
    if txt in ("exit", "quit"):
        return "__end__"
    return "generate_question" if (state.get("position", "")) else "collect_info"

builder = StateGraph(State)
builder.add_node("collect_info", collect_info)
builder.add_node("generate_question", generate_question)
base_map = {n: n for n in ("collect_info", "generate_question")} | {"__end__": END}
builder.add_conditional_edges(START, router, base_map)
builder.add_conditional_edges("collect_info", router, {**base_map, "collect_info": END})
builder.add_edge("generate_question", END)
app = builder.compile(checkpointer=MemorySaver())
```

| 挂载位置 | 映射表 | 为什么 |
| --- | --- | --- |
| `START` 条件边 | `base_map` | 开局判断：没岗位→收集；有岗位→直接出题；exit→结束 |
| `collect_info` 后条件边 | `{**base_map, "collect_info": END}` | 问完立刻再判一次：信息补全→转 `generate_question`；还没补全→**改成 END**，暂停等用户下一句话 |
| `generate_question → END` | 普通边 | 题出完结束这一轮；position 已清空，下一轮重新收集 |

> 同一个 `router` 在两处被挂：它返回同一个 `"collect_info"` 时，在 `START` 处去往 `collect_info`，在 `collect_info` 之后却去往 `END` —— 因为第二张映射表把它覆盖成了 `END`。若没有这个覆盖，追问完会立刻再进 `collect_info`，模型自问自答死循环。

### 8. 主循环：thread_id 只生成一次

```python
if __name__ == "__main__":
    import uuid
    cfg = {"configurable": {"thread_id": str(uuid.uuid4())}}
    while True:
        user_in = input("你：").strip()
        if not user_in:
            continue
        if user_in.lower() in ("exit", "quit"):
            break
        print("助手：", end="")
        res = app.invoke({"messages": [HumanMessage(content=user_in)]}, cfg)
```

- `thread_id` 生成一次，整个 `while` 复用 → 每次 `invoke` 都会恢复同一 thread 的状态。
- 每轮只传新的 `HumanMessage`；旧的 `messages` 由 checkpointer 恢复并追加。
- 每轮换一个 `thread_id` = 每次失忆。

### 9. 一轮对话实际怎么走

| 轮次 | 用户说 | `router` 看到 | 走向 | 发生什么 |
| --- | --- | --- | --- | --- |
| 1 | 「我要面 Python 后端」 | 无 position（且不是 exit） | `collect_info` | 模型只追问缺的信息（纯文本，parse 失败）→ 回填 `AIMessage` → `collect_info` 后的 `router` 又判：无 position → 映射到 **END**，等下一句 |
| 2 | 「技术栈 Django，难度中等」 | 仍无 position | `collect_info` | 模型现在拿到了齐的信息 → 输出 JSON → 解析成功 → 写入 position/tech_stack/difficulty → 条件边 `router` 看到 position → 同一轮继续 `generate_question` → 3 道题 → 清空槽位 → END |
| 3 | 「再来一组」 | 无 position | `collect_info` | 又开始收集，可以换岗位出题 |
| 任意 | 「exit」 | router → `__end__` | END | 结束 |

### 10. 这个 Demo 的边界（教学版 vs 生产版）

| 教学版写法 | 生产要补什么 |
| --- | --- |
| `MemorySaver` 存在进程内存 | 重启即丢、多实例不共享 → 持久化 checkpointer 或状态表（见「最小闭环」几篇） |
| `api_key="LLM 模型 key"` 是占位 | 读环境变量 / 配置中心 |
| 没有 try/except、超时、重试 | 补异常处理与重试策略 |
| 没校验「恰好 3 道题」或题目结构 | 用 Pydantic / 规则做结构校验 |
| `JsonOutputParser` 失败一律当「还在追问」 | 生产要区分「确实缺信息」与「模型乱说」 |
| `input()` 控制台循环 | 改成接口 + 状态表，跨 HTTP 请求续跑 |

## 常见误区

- **让节点自己决定下一跳**：节点只返回要更新的字段；跳哪里是 `router` 读 state 决定的事。
- **追问的回复不写回 messages**：下一次模型看到的历史里没有自己问过什么，会重复追问。
- **只把 `state["messages"]` 传给 `llm_call` 却忘了它会 copy**：原列表不会被污染，但反过来也别忘了新 `HumanMessage` 要自己 append 进 `msg_list`。
- **每轮新建 `thread_id`**：checkpointer 找不到旧线程，等于失忆。
- **出题后不清空 `position`**：下一轮 `router` 一直把你送去 `generate_question`，再也没机会追问。
- **`MessagesPlaceholder("messages")` 的变量没传**：`chain.stream({"messages": msg_list})` 的键必须和占位符名字一致。
- **流式只 print 不累加**：`full_text` 为空，解析必然失败、每轮都当追问。
- **以为 `MemorySaver` 能上生产**：它是进程内示例存储。

## 自测（带答案）

1. `State` 为什么要继承 `MessagesState`，又加了哪三个字段？
   答：继承 `MessagesState` 直接复用它的 `messages` 列表与追加 reducer；另加 `position`、`tech_stack`、`difficulty` 三个业务槽位。
2. 第二轮用户只说「技术栈 Django，难度中等」，模型怎么知道还缺什么？
   答：`llm_call` 每次都把 `state["messages"]`（含上一轮的追问与这一轮的回答）通过 `MessagesPlaceholder("messages")` 一起给模型，模型自己看历史判断齐没齐。
3. `collect_info` 什么时候返回 `messages`，什么时候返回三个字段？
   答：`safe_parse(ai_txt)` 为 `None`（模型在追问）→ 返回 `messages:[AIMessage]`；解析成功（纯 JSON）→ 返回三个字段、不追加 AI 消息。
4. 为什么 `collect_info` 之后的条件边要把 `collect_info` 映射成 `END`？
   答：如果照 `base_map` 映射，追问完就立刻又进 `collect_info` 自问自答循环；改成 END 才能在本轮结束时把控制权交回用户。
5. `generate_question` 为什么要把 `position` 清空？
   答：`router` 用 `state.get("position")` 判断该收集还是该出题；清空后下一轮才能重新走收集流程。
6. 这个 Demo 的 `MemorySaver` 有什么限制？
   答：只在进程内存里，重启就丢、多实例不共享；仅适合演示，生产需持久化 checkpointer 或状态表。

## 面试题

1. **你怎么设计一个「先收集信息、信息齐了再出题」的 LangGraph？**
   答：`State` 继承 `MessagesState` 加 `position`/`tech_stack`/`difficulty`；两个节点 `collect_info`（LLM 判断并追问/抽 JSON 填槽）与 `generate_question`（按字段出题后清空槽位）；`router` 按「最后一条人类消息是否 exit、position 是否已有值」返回下一跳；`START` 与 `collect_info` 后各挂一条条件边，并在 `collect_info` 的映射里把 `collect_info → END`；编译时挂 checkpointer，按 `thread_id` 存会话。
2. **同一个 `router` 挂在两个位置，怎么防止追问后自循环？**
   答：第二次挂条件边时给它单独的路径映射 `{**base_map, "collect_info": END}`：追问（未解析出 JSON）时 `router` 也返回 `"collect_info"`，但在这张映射表里它指向 `END`，本轮结束等用户；只有信息齐时 `router` 返回 `"generate_question"` 才继续出题。
3. **多轮对话的记忆是从哪里来的？`thread_id` 起什么作用？**
   答：`builder.compile(checkpointer=MemorySaver())` 挂上 checkpointer；每次 `app.invoke(..., cfg)` 带 `{"configurable": {"thread_id": ...}}`，LangGraph 按 thread 保存/恢复每轮状态（含 messages），所以同一 thread 的新输入是追加在旧历史上；换 thread 就是全新会话。
