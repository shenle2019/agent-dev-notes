# A2A 接力调度器：三道校验，一个纯函数

## 一句话说清

上游 Agent 只在信封里「建议」下一个专家；`decide_next_agent(envelope)` 用三道关卡——置信度熔断、建议非空、白名单——决定是否采纳，命中就返回下一个 Agent 名，否则返回 None。

## 要解决的问题

1. 为什么不能让上游的 `next_agent` 直接生效？
2. 三道校验的顺序和阈值是什么？
3. 白名单为什么用不可变元组？当前白名单允许哪些接力？
4. 为什么 dispatcher 只返回名字，不实际调用下一个 Agent？

## 知识地图

```
A2AEnvelope(from_agent, next_agent, confidence)
      ↓ decide_next_agent(envelope)
① 置信度熔断：confidence < 0.6 → None
② 建议非空：  not envelope.next_agent → None
③ 白名单校验：next_agent 不在 HANDOFF_RULES[from_agent] → None
      ↓ 全部通过
return next_agent
```

## 核心概念

```python
# app/agent/a2a/dispatcher.py
CONFIDENCE_THRESHOLD = 0.6

HANDOFF_RULES: dict[str, tuple[str, ...]] = {
    "learning_evaluator": ("difficulty_learner", "note_archiver"),
}

def decide_next_agent(envelope: A2AEnvelope) -> str | None:
    if envelope.confidence < CONFIDENCE_THRESHOLD:
        return None
    if not envelope.next_agent:
        return None
    allowed = HANDOFF_RULES.get(envelope.from_agent, ())
    if envelope.next_agent not in allowed:
        return None
    return envelope.next_agent
```

| 关卡 | 判定 | 拦截时返回 | 防的是什么 |
| --- | --- | --- | --- |
| ① 置信度熔断 | `confidence < 0.6` | None | 低质量输出往下游扩散 |
| ② 建议非空 | `not next_agent` | None | 上游没建议就别接力 |
| ③ 白名单 | `next_agent not in HANDOFF_RULES.get(from_agent, ())` | None | 越权接力，任意 Agent 互相调用 |

**三个设计决策**

1. **dispatcher 是纯函数**：只读输入返回字符串，无副作用、易测试。
2. **try/except 静默降级**：在调用侧做兜底，A2A 出错不拖垮评分。
3. **不实际调用下一个 Agent**：它只产出「建议信号」，谁执行由上层（路由/前端）决定。

## 流程与对比

**边界值**

| 输入 | 结果 |
| --- | --- |
| confidence = 0.59，next_agent 合法 | None（熔断） |
| confidence = 0.6，next_agent 合法 | 通过（`<` 而不是 `<=`） |
| next_agent = None | None |
| from_agent 不在白名单表里 | None |
| from_agent = learning_evaluator，next_agent = "note_archiver" | "note_archiver" |
| from_agent = learning_evaluator，next_agent = "quiz_agent" | None |
| from_agent = unknown，next_agent = "difficulty_learner" | None |

**白名单的演进**：初版只放行 `learning_evaluator → difficulty_learner`；最终仓库把 `note_archiver` 也加进了同一条规则——评分之后真正接上 handler 的是笔记归档 Agent。

## 常见误区

- **在 dispatcher 里直接调下一个 Agent**：会让它变成有副作用的调度中心；返回值只是建议，谁执行由调用方决定。
- **用 `<= 0.6` 熔断**：会把 0.6 这条合法线也拦掉；代码写的是 `<`，恰好 0.6 放行。
- **白名单用 list 存**：可变容器容易被运行时改掉；用 tuple 表达「不可变规则」。
- **只校验 next_agent 是否存在，不校验来源**：任意 Agent 都能指定自己想去的地方，等于没有权限控制。
- **低置信度也返回 next_agent 交给前端判断**：把门槛留在最外层，低质量链条就扩散了。

## 自测（带答案）

1. `decide_next_agent` 的三道校验按什么顺序？各自条件是什么？
   答：① `confidence < 0.6` → None；② `not envelope.next_agent` → None；③ `next_agent not in HANDOFF_RULES.get(from_agent, ())` → None；都通过返回 next_agent。
2. 置信度阈值是多少？边界怎么算？
   答：0.6，`<` 才拦，`0.6` 恰好合法。
3. 现在的白名单里有哪条规则？
   答：`learning_evaluator → ("difficulty_learner", "note_archiver")`。
4. 为什么 dispatcher 不直接调用下一个 Agent？
   答：它只做「要不要接力」的决策；执行交给上层 Orchestrator/前端触发，保持「上游建议、调度器校验、执行者执行」的权责分离。

## 面试题

1. **多 Agent 接力时如何防止低质量结果污染下游？**
   答：三重把关：上游在信封里给出 confidence 与 next_agent；调度器做阈值熔断（<0.6 不接力）、空值终止、白名单校验；执行方只在通过校验后触发。另外还可以加日志/监控观察拦截率。
2. **为什么用白名单而不是黑名单？**
   答：白名单默认拒绝，新增 Agent 必须显式授权；黑名单默认放行，新出现的下游天然会被允许，越权面更大。白名单用不可变 tuple，防止运行时被改。
3. **纯函数的好处是什么？怎样测试它？**
   答：无副作用、同输入同输出；直接用构造好的 A2AEnvelope 调它断言返回值即可，例如 confidence=0.59 → None、0.6 → "note_archiver"、越权 → None，不需要数据库或网络。
