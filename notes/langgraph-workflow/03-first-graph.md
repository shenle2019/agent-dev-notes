# 第一张图：State → Node → Edge → END 的最小闭环

## 一句话说清

建图只有五步：定义状态、写节点、建 StateGraph、连边设入口、编译运行。图跑起来的那一刻，四个要素必须一一对齐。

## 要解决的问题

1. 一个能执行的最小 LangGraph 程序有哪些必备部件？
2. `StateGraph`、`add_node`、`add_edge`、`compile` 各自做什么？
3. 为什么 `builder.compile().invoke(...)` 才能运行？
4. 「最小闭环」怎么验证它真的成为工作流了？

## 知识地图

```
① 定义状态结构  class MyState(TypedDict): name: str
② 编写节点函数  def say_hello(s) -> {"name": ...}
③ 初始化构建器  builder = StateGraph(MyState)
④ 装配拓扑      add_node / set_entry_point / add_edge
⑤ 编译并执行    builder.compile().invoke({"name": "World"})
```

## 核心概念

| 要素 | 代码 | 角色 |
| --- | --- | --- |
| 状态结构 | `TypedDict` 或 `BaseModel` | 共享文件夹，规定有哪些字段 |
| 节点 | 普通函数 `state -> dict` | 工位，处理数据并回写 |
| 入口 | `builder.set_entry_point("greet")` | 第一个执行的节点 |
| 边 | `builder.add_edge("greet", END)` | 传送带，定义流转 |
| 图构建器 | `StateGraph(MyState)` | 骨架容器 |
| 编译 | `.compile()` | 把图变成可执行对象 |
| 运行 | `.invoke(初始状态)` | 传入初始数据，得到最终状态 |

## 流程与对比

```python
from typing import TypedDict
from langgraph.graph import StateGraph, END

class MyState(TypedDict):
    name: str

def say_hello(s: MyState) -> dict:
    return {"name": f"Hi, {s['name']}!"}

builder = StateGraph(MyState)
builder.add_node("greet", say_hello)
builder.set_entry_point("greet")
builder.add_edge("greet", END)

graph = builder.compile()
res = graph.invoke({"name": "World"})
print(res)   # {'name': 'Hi, World!'}
```

**闭环验收：四个要素逐一对齐**

| 代码 | 对应概念 | 是否具备 |
| --- | --- | --- |
| `MyState` | 状态载体 | ✓ |
| `say_hello` | 处理节点 | ✓ |
| `add_edge(...)` | 流转路径 | ✓ |
| `END` | 终止标识 | ✓ |

**带固定流水线的最小例子（三步顺序）**

```
load_input → process → save
```

每步都只需要 `return {...}` 说明改了哪个字段；未被返回的字段原样保留。

## 常见误区

- **忘了 `compile`**：`StateGraph` 只是构建器，不能直接 `invoke`。
- **节点返回值写成修改入参**：直接 `state["x"] = ...` 不会报错，但规范的写法是返回字段字典，由框架合并。
- **没有接 `END`**：流程要么报错，要么不知道在哪儿停。
- **以为 `invoke` 的返回是模型输出**：它返回的是最终状态字典，模型输出只是其中一个字段。

## 自测（带答案）

1. 最小图的五步顺序是什么？
   答：定义状态 → 写节点 → 初始化 `StateGraph` → 装配节点/入口/边 → 编译并 `invoke`。
2. `set_entry_point` 和 `add_edge(..., END)` 分别定义什么？
   答：入口节点是谁、流程到哪儿结束。
3. 节点返回值有什么约定？
   答：返回一个字典，键是状态字段，值是要覆盖写入的内容。
4. 没有 `add_edge` 的图能跑吗？
   答：单节点图只要设了入口、后面没有要去的节点，需要接 END；多节点不连边只会跑入口节点后结束或报缺少出口。不要省略出口。

## 面试题

1. **用 LangGraph 写一个最小可运行例子，并说明哪几行最关键。**
   答：`StateGraph(MyState)` 定义状态模型；`add_node` 注册节点；`set_entry_point` 指定入口；`add_edge("greet", END)` 接出口；`compile().invoke(...)` 的执行句。
2. **LangGraph 中 State 的字段合并规则是什么？**
   答：节点返回的字典会按字段合并回共享状态，未返回的字段保留原值；要为某个字段指定 reducer（如追加列表）可用 `Annotated[list, operator.add]`。
3. **为什么说 `state` 的 schema 是工作流的骨架？**
   答：它决定了节点之间能传什么、每个节点该读什么写什么；字段清晰了，节点职责才拆得开。
