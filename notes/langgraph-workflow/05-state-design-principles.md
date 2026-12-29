# 工作流状态设计原则：三类字段与三条铁律

## 一句话说清

State 决定数据如何存取，Node 决定代码如何拆分。好的状态设计就是三条：字段分三类、保持轻量化可持久化、面向前端渲染。

## 要解决的问题

1. 状态里该放什么、不该放什么？
2. 为什么要把输入、产出、控制字段分开？
3. 长流程断点后，状态靠什么恢复？
4. 为什么生产要用 Pydantic 而不是裸 dict？

## 知识地图

```
State（数据层）
  ├─ 输入类（原料） user_id / session_id / run_id / topic / answer
  ├─ 产出类（成品） learning_task / exercise_question / feedback / report
  └─ 控制类（控制器） current_step / is_completed / status
设计铁律：轻量化 · 可持久化 · 结构化（面向前端）
```

## 核心概念

| 类别 | 存什么 | 例子 |
| --- | --- | --- |
| 输入类 | 用户/外部传入的流程原料 | `user_id`、`session_id`、`run_id`、`topic`、`answer` |
| 产出类 | 模型/系统生成的成品 | `learning_task`、`exercise_question`、`feedback`、`report`、`score` |
| 控制类 | 流程追踪与控制元数据 | `current_step`、`is_completed`、`status` |

**生产级 State 的三个原则**

1. **硬性隔离**：输入、产出、控制三类字段各归各位，谁写的字段谁负责。
2. **轻量化 + 持久化**：只放核心参数，详细日志另存；状态必须落库，不能只存内存。
3. **结构化、面向前端**：用列表/字典描述题目、评分明细，前端拿起来直接渲染。

## 流程与对比

**裸 dict vs Pydantic 模型**

| 裸 dict | Pydantic |
| --- | --- |
| 无类型校验 | 强类型，字段错了当场报 |
| 结构随意 | 字段与默认值显式声明 |
| 序列化行为不稳定 | 自带 `model_dump()`，适合存 JSON |
| 扩展靠约定 | 新字段给默认值即可平滑升级 |

```python
from pydantic import BaseModel, Field

class LearningWorkflowState(BaseModel):
    run_id: str | None = None
    user_id: int
    session_id: int
    request_text: str
    quiz: dict = Field(default_factory=dict)
    answers: list = Field(default_factory=list)
    score: int = 0
    weaknesses: list[str] = Field(default_factory=list)
    status: str = "created"
```

**把状态做坏的典型写法**

```
把原始 HTML、整段模型思考过程、每个节点的调试日志都塞进 state
→ state 越来越重，持久化很贵，前端要自己解析长文本
```

## 常见误区

- **把日志、堆栈、完整对话原文都放进 State**：应只留核心结果，日志独立存。
- **一个 `data: str` 字段装一切**：前端每次都得解析字符串，应拆成结构化字段。
- **把「用户是谁、会话是什么」当产出**：输入类只读，不该被节点改写。
- **以为内存里的 state 天然可恢复**：不持久化，重启即丢。

## 自测（带答案）

1. State 的三类字段分别举两个例子。
   答：输入类 `user_id`、`session_id`；产出类 `score`、`report`；控制类 `status`、`is_completed`。
2. 「轻量化」具体指什么？
   答：State 里只放流程流转需要的核心数据；大日志、原始文档、Trace 放独立存储。
3. 为什么用 `run_id` 而不是 session_id 来恢复流程？
   答：一个会话里可能有多次流程运行，session_id 粒度太粗；run_id 唯一标识一次运行，对应一份状态。
4. Pydantic 的三个优势是什么？
   答：强类型校验、有默认值易于扩展、可读性强且可稳定序列化。

## 面试题

1. **讲一下你设计 Agent 工作流 State 的原则。**
   答：字段分输入/产出/控制三类；保持轻量并在节点间最小必要传递；用 Pydantic 声明类型与默认值；state 必须可持久化（按 run_id 落库）；产出字段结构尽量直接对应前端要渲染的数据。
2. **`run_id` 在架构中承担什么角色？**
   答：全局运行标识。服务层用它建 thread_id 给 checkpointer，也用它写 `workflow_runs` 表，提交/查询时凭它恢复状态。
3. **为什么把状态设计成「面向前端」？**
   答：减少联调成本，避免前端二次解析模型文本；结构变了类型检查会提醒，展示更稳定。
