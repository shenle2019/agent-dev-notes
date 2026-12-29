# 三个角色：LangChain、LangGraph 与 Agent

## 一句话说清

LangChain 是打造工具的手脚，LangGraph 是控制流程的脉络，Agent 是带工具包、能自己拿主意的工匠。三者不是同一件事。

## 要解决的问题

1. LangChain 到底提供哪些能力？
2. LangGraph 与 LangChain 的边界在哪里？
3. Agent 在 LangGraph 里是什么角色？
4. 同一段需求，用「图」描述比起用「链」描述多出了什么？

## 知识地图

```
LangChain  —— 工具库 / 基础设施：模型接入、提示词、链、记忆、检索
LangGraph  —— 流水线调度：State、Node、Edge、Conditional Edge、END
Agent      —— 给图里的某个节点配上工具，让它会自己决定调用什么
```

## 核心概念

| 概念 | 含义 | 类比 |
| --- | --- | --- |
| LangChain | 面向 LLM 应用的开发工具库，覆盖数据摄入到输出解析 | 单个工匠 |
| LangGraph | 用图描述流程、控制节点流转的编排框架 | 流水线调度系统 |
| Agent | 能自主判断并调用工具的智能节点 | 带工具包的工匠 |
| State | 共享数据容器（TypedDict 或 Pydantic 模型） | 团队共享文件夹 |
| Node | 执行单元，接收状态并返回要更新的字段 | 流水线工位 |
| Edge | 节点间的流转路径 | 工位间的传送带 |
| Conditional Edge | 根据状态决定走哪条边 | 分流闸门 |
| END | 流程出口 | 成品出口 |

**LangChain 的五层核心能力**

1. 模型接入层：统一调用多厂商模型（适配器）。
2. 提示词层：标准化提示词模板。
3. 链式组合层：用 LCEL 的 `|` 运算符串联组件。
4. 记忆层：管理多轮对话的历史上下文。
5. 文档处理与检索层：RAG 全套组件。

## 流程与对比

**一个节点内部的三步**

```
读状态（从 state 取 question）
  → 内核执行（LangChain 的 prompt | llm | parser）
  → 写回状态（return {"answer": ...}；未返回的键保持不变）
```

**两种边与终止**

| 名称 | 行为 |
| --- | --- |
| 普通边 | A 完成后无条件进入 B |
| 条件边 | 读状态判定，例如 score ≥ 60 → 通过节点，否则 → 补习节点 |
| END | 所有路径的最后出口，标记结束 |

**最小状态定义**

```python
from typing import TypedDict, List

class ChatState(TypedDict):
    question: str
    answer: str
    score: float
    history: List
```

## 常见误区

- **把 LangGraph 当 LangChain 的升级版**：它不替代 tool、model 这些组件，只多了一层编排。
- **以为节点可以随意改整个 state**：节点只返回要变更的字段，框架负责合并。
- **没有类型约束也能跑**：最小 Demo 可以用 dict，但生产要用 Pydantic 给默认值和校验。
- **把「条件边」写成节点里的 if 返回不同文本**：真正的分支是函数返回下一个节点的名字，由图来走。

## 自测（带答案）

1. 用一句话区分 LangChain 与 LangGraph 的分工。
   答：LangGraph 管「怎么跑」（调度与状态），LangChain 管「跑什么」（模型、提示词、解析等具体能力）。
2. 节点函数的两条输入输出约定是什么？
   答：入参是共享状态，返回值是「要更新状态的字段」字典。
3. 条件边的最小用法是什么？
   答：写一个读 state 的函数，返回下一个节点的名称（或 END 的映射），再 `add_conditional_edges`。
4. 为什么说 Agent 是「特殊节点」？
   答：它自身会决定调用哪个工具、调用几次；在 LangGraph 里它仍然只是图上的一个节点，返回状态更新。

## 面试题

1. **LangGraph 的 State 是什么？和普通函数参数有什么不同？**
   答：State 是跨节点共享、可被逐节点部分更新的结构化数据容器（TypedDict / Pydantic）。普通函数参数是局部变量，函数返回就没了，无法被下一个节点读、也无法持久化。
2. **用 LangGraph 实现「答对走通过、答错走补习」，技术要点是什么？**
   答：定义包含 score 的 State；写条件判断函数读 score 返回目标节点名；用 `add_conditional_edges` 装配；两条分支最后都接 END。
3. **LangGraph 兼容已有的 LangChain 代码吗？**
   答：兼容。节点内部可以直接 `prompt | llm | parser` 的链，图的引入不需要重写已封装的调用。
