# 统一消息信封：从裸字典到强类型契约

## 一句话说清

信封是 Agent 间的「外交语言」：项目实现把它收窄成 5 个字段的 Pydantic 模型 `A2AEnvelope`——谁发的、什么类型、业务负载、建议下一个专家、可信度；业务数据放 payload，建议放 next_agent，是否采信交给调度器。

## 要解决的问题

1. 为什么不能用裸字典互传？
2. 演示版 Envelope（9 字段）和项目版 A2AEnvelope（5 字段）有什么区别？
3. 五个字段各管什么？哪些字段是可选的、默认值是什么？
4. 契约放在哪里，怎么保证一定合法？

## 知识地图

```
裸字典：字段靠人记 → 上游改名 → 下游静默失败
  ↓ 立契约
demo Envelope(TypedDict，9 字段)：message_id / run_id / from_agent / to_agent /
        schema_version / payload_type / payload / next_hint / confidence
  ↓ 项目收敛（只留最小必要字段）
A2AEnvelope(BaseModel，5 字段)：from_agent / payload_type / payload / next_agent / confidence
  ↓ 写入状态
LearningWorkflowState.a2a_envelope: dict（model_dump()）
```

## 核心概念

**A2AEnvelope（`app/agent/a2a/envelope.py`）**

| 字段 | 类型 | 默认 | 含义 |
| --- | --- | --- | --- |
| `from_agent` | `str` | 必填 | 消息来源 Agent 名称 |
| `payload_type` | `str` | 必填 | 业务载荷类型，如 `weak_points` |
| `payload` | `dict[str, Any]` | `{}` | 业务数据 |
| `next_agent` | `str \| None` | `None` | 建议的下一个专家 Agent |
| `confidence` | `float` | `1.0` | 输出可信度，约束 `ge=0.0, le=1.0` |

`confidence` 的约束用 `Field(ge=0.0, le=1.0)` 写进模型：非法值在构造时就被拒绝。

**演示版 Envelope（`A2A_code/agents_core.py`，TypedDict）**

| 字段 | 说明 |
| --- | --- |
| message_id | `msg_` + uuid4 hex 前 12 位，单条消息 id |
| run_id | 整个会话追踪号 |
| from_agent / to_agent | 发送方 / 接收方 |
| schema_version | `"1.0"` |
| payload_type / payload | 同项目 |
| next_hint | 下一步建议（默认 = to_agent） |
| confidence | 默认 0.9 |

**三个关键差异**

| | 演示版 | 项目版 |
| --- | --- | --- |
| 建模方式 | TypedDict（只有类型提示，运行时不校验） | Pydantic BaseModel（运行时强制校验） |
| 下游指引 | `to_agent` + `next_hint` | 只有 `next_agent`（建议，不是收件人） |
| 追踪字段 | message_id / run_id / schema_version 在信封里 | 不放信封；`run_id` 放进 payload |

## 流程与对比

**实际构造（评分节点里的信封）**

```python
envelope = A2AEnvelope(
    from_agent="learning_evaluator",
    payload_type="weak_points",
    payload={"run_id": run_id, "score": score,
             "weaknesses": weaknesses, "review": review},
    next_agent="note_archiver" if has_weakness else None,
    confidence=0.9 if has_weakness else 0.4,
)
# 写进工作流状态、随 workflow_runs.state_json 持久化
"a2a_envelope": envelope.model_dump()
```

- 有薄弱点 → `next_agent="note_archiver"`、`confidence=0.9`；
- 没有薄弱点 → `next_agent=None`、`confidence=0.4`（由调度器熔断）。

**两处导出入口**

```python
# app/agent/a2a/__init__.py
from app.agent.a2a.dispatcher import decide_next_agent
from app.agent.a2a.envelope import A2AEnvelope
__all__ = ["A2AEnvelope", "decide_next_agent"]
```

**Pydantic 校验在什么时候生效**

`A2AHandoffService.dispatch` 里 `A2AEnvelope(**envelope_data)`：字段缺失或 confidence 越界会抛异常，被 `except Exception` 捕获后返回 `blocked`「A2A 信封格式非法」，不会把脏信封传下去。

## 常见误区

- **把 `next_agent` 当成一定会执行的下一个节点**：它只是上游的建议，要经调度器三重校验 + 前端触发才可能被采纳。
- **往信封里加十几个字段**：项目版故意只保留 5 个最小必要字段，防止过度设计；追踪信息放 payload。
- **用 TypedDict 当运行时校验**：TypedDict 只是静态类型提示，运行时给错类型不会报错；要强制就用 Pydantic。
- **confidence 设成 1.0 就以为不会出错**：默认 1.0 只是「没提供时不熔断」；真正该由业务给出可信度。
- **payload 里混入非业务字段**：会让通信不纯粹。

## 自测（带答案）

1. `A2AEnvelope` 的五个字段与各自默认值？
   答：from_agent（必填）、payload_type（必填）、payload=dict（默认 {}）、next_agent=None、confidence=1.0（0~1）。
2. 为什么 `next_agent` 不叫 `to_agent`？
   答：它是上游的建议，不是确定的收件人；要不要采信由调度器决定。
3. `envelope.model_dump()` 出现在哪一步，为什么？
   答：评分节点返回状态字典时，把信封转成 dict 存进 `a2a_envelope`，这样它能随 `workflow_runs.state_json` 持久化并传给路由层。
4. 传入非法信封（confidence=1.5）会发生什么？
   答：`A2AEnvelope(**envelope_data)` 抛 ValidationError，A2AHandoffService 捕获后返回 status=blocked「A2A 信封格式非法: ...」。

## 面试题

1. **A2A 的消息契约为什么用 Pydantic 而不是 dict？**
   答：dict 靠人记字段，上游改名字下游静默失败；Pydantic 定义字段类型与约束（confidence 0~1）、缺字段立即报错，契约可模型化、可测试、可复用。
2. **你的信封里为什么没有 message_id 和 run_id？会不会无法追踪？**
   答：项目版只取最小必要字段；run_id 放在 payload 与工作流状态里，由 workflow_runs 记录；每一条信封的来源与去向由 from_agent / next_agent 表达。字段多寡取决于要解决的问题，不是越多越好。
3. **信封里哪一字段最容易被误用？为什么？**
   答：next_agent——上游只给建议，调度器要校验置信度、非空、白名单，最后由执行方（前端/路由）触发；越权信任 next_agent 会把低质量结果扩散到下游。
