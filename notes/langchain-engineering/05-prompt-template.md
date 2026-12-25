# 提示词模板与 LCEL：把「怎么问」写成可复用的代码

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
