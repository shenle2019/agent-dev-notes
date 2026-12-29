# A2A 统一派发服务：让建议变成可执行

## 一句话说清

dispatcher 只会说「可以」或「不行」，A2AHandoffService 负责把「可以」变成真正的调用：校验信封 → 找 handler → 调 handler → 返回状态；没有 handler 就 pending，handler 抛错就 failed，核心链路不受影响。

## 要解决的问题

1. `decide_next_agent` 只返回名字，这个结果怎么变成实际的下游调用？
2. 新的下游 Agent 怎么接入，而不用改分发代码？
3. 派发时可能出现哪些状态？每个 status 什么含义？
4. 现有真正的 handler 是谁，它做了什么？

## 知识地图

```
A2AHandoffService.dispatch(envelope_data, context)
  ┌ envelope_data 为空 → skipped「没有 A2A 信封」
  ├ A2AEnvelope(**envelope_data) 抛错 → blocked「格式非法」
  ├ decide_next_agent(envelope) → None
  │     next_agent 为空 → skipped；否则 → blocked「未通过 A2A 调度校验」
  ├ _handlers 无该 Agent → pending「handler 尚未实现」
  ├ handler 抛错 → failed「目标 Agent 执行失败: ...」
  └ handler 成功 → dispatched + data
```

## 核心概念

| 状态 | 触发条件 | 含义 |
| --- | --- | --- |
| `skipped` | 没有信封 / 上游没有建议 next_agent | 本轮不接力 |
| `blocked` | 信封格式非法 / 置信度不足 / 越权 | 被校验拦截 |
| `pending` | 有合法 next_agent，但没有注册 handler | 目标 Agent 还没接上 |
| `failed` | handler 抛异常 | 目标 Agent 执行失败 |
| `dispatched` | handler 返回成功 | 已派给下游 Agent |

**注册表与 handler 签名**

```python
HandoffHandler = Callable[[Session, A2AEnvelope, dict[str, Any]], dict[str, Any]]

class A2AHandoffService:
    _handlers: dict[str, HandoffHandler] = {}

    @classmethod
    def register_handler(cls, agent_name: str, handler: HandoffHandler) -> None:
        cls._handlers[agent_name] = handler

    def dispatch(self, envelope_data, context=None) -> dict[str, Any]: ...
```

- 类级字典统一注册：新增下游只加一条 `register_handler`，分发代码不动；
- `dispatch` 的返回统一是 `{status, next_agent, reason, (data)}`。

## 流程与对比

**dispatch 的六条路径（源码节选）**

```python
def dispatch(self, envelope_data, context=None):
    if not envelope_data:
        return self._result("skipped", None, "没有 A2A 信封")
    try:
        envelope = A2AEnvelope(**envelope_data)
    except Exception as exc:
        return self._result("blocked", None, f"A2A 信封格式非法: {exc}")
    next_agent = decide_next_agent(envelope)
    if not next_agent:
        status = "skipped" if not envelope.next_agent else "blocked"
        return self._result(status, envelope.next_agent, "未通过 A2A 调度校验")
    handler = self._handlers.get(next_agent)
    if handler is None:
        return self._result("pending", next_agent, "目标 Agent handler 尚未实现")
    try:
        data = handler(self.db, envelope, context or {})
    except Exception as exc:
        print(...); return self._result("failed", next_agent, f"目标 Agent 执行失败: {exc}")
    return self._result("dispatched", next_agent, "已派发下一个 Agent", data)
```

**现有的 handler：note_archiver**

```python
def _handle_note_archiver(db, envelope, context):
    user_id = context.get("user_id")
    if user_id is None:
        raise ValueError("缺少 user_id，无法生成学习笔记")
    state = context.get("state")
    if isinstance(state, dict) and state:
        archive = NoteArchiveService(db).archive_from_state(int(user_id), state)
        return NoteService(db).save_learning_quiz_note(
            user_id=int(user_id), session_id=int(state["session_id"]),
            source_run_id=str(state["run_id"]), archive=archive)
    run_id = envelope.payload.get("run_id") ...
    # 没有 state 就用 run_id 从 workflow_runs 取 run 再 archive_from_run
```

- 注册：`A2AHandoffService.register_handler(NOTE_ARCHIVER_AGENT, _handle_note_archiver)`（`NOTE_ARCHIVER_AGENT = "note_archiver"`）。
- 优先用 context 里的完整 state 归档；没有 state 时退回用 `payload["run_id"]` 查 `WorkflowRunService.get_run_or_404`。

**difficulty_learner 呢？** 白名单里有它，`AGENT_CONFIG` 里也登记了，但**没有注册 handler** → 真正派发时返回 `pending`。「建议通过但下游还没接上」就是 pending 的典型场景。

## 常见误区

- **把 dispatch 当成「一定会执行」**：它可能是 skipped / blocked / pending / failed，只有 dispatched 才真的调了 handler。
- **为每个新 Agent 改 if/elif**：用注册表；`_handlers` 类变量 + `register_handler` 才是可扩展的做法。
- **handler 抛错直接往上冒**：会让核心评分接口 500；应捕获成 failed 状态并记录日志。
- **只靠 payload.run_id 来找数据**：context 里已经有完整 state 时直接用，省一次 DB 查；只在没有的时候退回 run_id。
- **忘记 user_id**：handler 第一行就用 `context.get("user_id")`，没有会 `ValueError` → failed。

## 自测（带答案）

1. `A2AHandoffService.dispatch` 的五个 status 分别什么情况下出现？
   答：skipped（没信封/没建议）；blocked（格式非法或校验不过）；pending（无 handler）；failed（handler 抛错）；dispatched（handler 成功）。
2. 新增一个下游 Agent 需要动哪些地方？
   答：写一个 `HandoffHandler(db, envelope, context) -> dict`，调用 `A2AHandoffService.register_handler("名字", handler)`；同时保证白名单 HANDOFF_RULES 里有对应的 from→to 规则。
3. 为什么 `_handlers` 放在类变量上？
   答：全局注册表，与实例无关；每个请求 new 一个 service 实例后仍能读到同一个表。
4. `_handle_note_archiver` 的第一条校验是什么？
   答：`user_id = context.get("user_id")`，没有就 `raise ValueError("缺少 user_id，无法生成学习笔记")`。

## 面试题

1. **「建议」和「执行」怎样解耦？**
   答：dispatcher 只做决策返回 Agent 名；A2AHandoffService 把名字映射到注册的 handler 并执行；上游节点只构造信封。三层：建议者、校验者、执行者各司其职。
2. **怎样设计一个可扩展的下游处理器注册机制？**
   答：类级 dict + 类方法 register_handler；handler 统一签名（db, envelope, context）→ dict；调用处按名字查表，查不到返回 pending；新增 Agent 只加注册不改调用方。
3. **派发失败要不要抛异常给用户？**
   答：不要。A2A 是增强体验的「插件」，失败时捕获成 failed / blocked / skipped 结果记录下来，核心的评分结果照常返回（静默降级、向下兼容）。
