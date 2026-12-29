# 在评分节点落地信封：4 处改动 + 真实代码

## 一句话说清

最小侵入地把信封接进学习测评：新增 `envelope.py`、`__init__.py` 导出、`state.py` 加一个 `a2a_envelope` 字段、评分节点在 return 里顺手构造信封——业务逻辑一行没改。

## 要解决的问题

1. A2A 信封在哪一步被构造？输入是什么？
2. `next_agent` 和 `confidence` 怎么由业务规则决定？
3. 为什么写在评分节点而不是路由层？
4. 改动的 4 个文件各自加了几行？

## 知识地图

```
learning.py: create_evaluate_and_review_node
  invoke_json(llm, evaluation prompt)
  → score 截断 [0,100] / weaknesses 过滤 / review 兜底
  → has_weakness = bool(weaknesses)
  → A2AEnvelope(from_agent="learning_evaluator", payload_type="weak_points",
                payload={run_id, score, weaknesses, review},
                next_agent="note_archiver" if has_weakness else None,
                confidence=0.9 if has_weakness else 0.4)
  → return {..., "a2a_envelope": envelope.model_dump(), "status": "completed"}
```

## 核心概念

**四处改动**

| # | 文件 | 改动 |
| --- | --- | --- |
| 1 | `app/agent/a2a/envelope.py`（新增） | 定义 `A2AEnvelope` 五个字段 |
| 2 | `app/agent/a2a/__init__.py`（新增） | 导出 `A2AEnvelope`、`decide_next_agent` |
| 3 | `app/agent/workflows/state.py`（+1 行） | `LearningWorkflowState` 增加 `a2a_envelope: dict[str, Any] = Field(default_factory=dict, ...)` |
| 4 | `app/agent/workflows/learning.py`（+~10 行） | 评分节点里构造信封并写入返回值 |

**业务规则**

- 有薄弱点（`bool(weaknesses)`）→ `next_agent="note_archiver"`、`confidence=0.9`；
- 无薄弱点 → `next_agent=None`、`confidence=0.4`（会被熔断）。

**payload 里有什么**：`run_id`、`score`、`weaknesses`、`review`。下游的归档处理器靠 `run_id` 或 context 里的完整 state 定位这次学习记录。

## 流程与对比

```python
# app/agent/workflows/learning.py（评分节点，节选）
def create_evaluate_and_review_node(llm=None, db: Any = None):
    from app.agent.a2a import A2AEnvelope   # 函数内导入，避免循环依赖

    def node(state: LearningWorkflowState) -> dict[str, Any]:
        data = invoke_json(llm, _build_dynamic_evaluation_prompt(state, db), provider="deepseek")
        score = int(data.get("score") or 0)
        score = max(0, min(score, 100))
        weaknesses = [str(item) for item in ensure_list(data.get("weaknesses")) if str(item).strip()]
        evaluation = {"score": score, "items": ensure_list(data.get("items"))}
        review = str(data.get("display_text") or data.get("review") or "本次练习已完成，请根据错题继续复习。")
        has_weakness = bool(weaknesses)
        envelope = A2AEnvelope(
            from_agent="learning_evaluator",
            payload_type="weak_points",
            payload={"run_id": _state_get(state, "run_id", ""), "score": score,
                     "weaknesses": weaknesses, "review": review},
            next_agent="note_archiver" if has_weakness else None,
            confidence=0.9 if has_weakness else 0.4,
        )
        return {"evaluation": evaluation, "score": score, "weaknesses": weaknesses,
                "review": review, "a2a_envelope": envelope.model_dump(),
                "status": "completed"}

    return node
```

**有薄弱点 vs 没有薄弱点**

| 条件 | next_agent | confidence | 结果 |
| --- | --- | --- | --- |
| 有薄弱点 | note_archiver | 0.9 | 通过阈值，白名单允许 → 可接力 |
| 没有薄弱点 | None | 0.4 | 熔断 + 建议为空 → 不接力 |

**为什么写在评分节点**：薄弱点只有评分结果出来才知道；`weaknesses` 是结果的一部分，信封紧随结果生成。写在节点里，信封就自然随 state 持久化（存进 state.json）。

## 常见误区

- **在节点里直接给下一个 Agent 发请求**：违背「上游只提建议」；发请求是调度层的事。
- **没有薄弱点也写 next_agent**：会让低置信度的无效接力触发下游。
- **`weaknesses` 不加过滤**：空字符串或 None 混进去会误判「有薄弱点」。
- **score 不截断**：LLM 可能返回 120 或 -5，需要 `max(0, min(score, 100))`。
- **把信封做成必填字段**：state 里默认 `{}`，旧数据没有这个字段也能正常读。

## 自测（带答案）

1. 这次接入一共改了哪四个文件，各是什么改动？
   答：新增 `a2a/envelope.py`（模型）与 `a2a/__init__.py`（导出）；`state.py` 加 `a2a_envelope` 字段；`learning.py` 评分节点构造信封并写入返回值。
2. 无薄弱点时信封长什么样？
   答：`next_agent=None`、`confidence=0.4`，payload 仍有 run_id/score/weaknesses/review（weaknesses 为空列表）。
3. 为什么要 `envelope.model_dump()`？
   答：state 里的 `a2a_envelope` 是 `dict`，要随 `workflow_runs.state_json` 做 JSON 序列化，模型对象要先转 dict。
4. 为什么 `from app.agent.a2a import A2AEnvelope` 写在函数内部？
   答：避免 learning 模块与 a2a 模块在导入期循环依赖，同时只在执行节点时加载。

## 面试题

1. **如果让你给现有的工作流节点加一个跨 Agent 信令，你会怎么设计？**
   答：先定义强类型信封，再在产出该结果的节点里构造并写进 state；调用侧只做校验和分发；信封里放业务定位 key（run_id）而不是依赖对象引用，这样能持久化、跨请求。
2. **业务上「有薄弱点就归档」这个规则放在哪里？**
   答：放在评分节点的信封构造处：`has_weakness = bool(weaknesses)` → 决定 next_agent 与 confidence；调度器只做通用校验（阈值/非空/白名单），不写业务判断。
3. **为什么 A2A 改造能做到「业务不变」？**
   答：信封是附加字段（a2a_envelope），不会改变原有返回（evaluation/score/weaknesses/review 照旧）；旧调用方不看这个字段也无影响，属于全量向下兼容。
