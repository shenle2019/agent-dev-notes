# 07 把笔记智能体接到 A2A 派发链上

> **一句话说清**：新增 `_handle_note_archiver` 并注册到 `A2AHandoffService` 的 handler 注册表——评分节点只写信封，真正调用 `archive_from_state` 的是这个 handler。

## 要解决的问题

- 上一章的 `A2AHandoffService.dispatch` 到达 `dispatcher` 判定通过后，下一步怎么真正执行下游？——要有一个 `note_archiver` 的 handler。
- handler 拿到的上下文是什么？`context = {"state": state, "user_id": user_id}`；`envelope` 里有 `payload.run_id`——两条路都能拿到数据。
- handler 抛异常时，派发服务要能兜住并返回 `failed`，不能让整个请求崩。

## 知识地图

```
A2AHandoffService.dispatch(envelope_data, context)
  ├─ 没有信封 → skipped
  ├─ A2AEnvelope 校验失败 → blocked
  ├─ decide_next_agent → None → skipped/blocked
  ├─ handler = _handlers.get(next_agent) → None → pending
  ├─ handler(db, envelope, context)   ← _handle_note_archiver
  │      ├─ state 可用 → archive_from_state(user_id, state) → save_learning_quiz_note(...)
  │      └─ 否则取 envelope.payload.run_id → get_run_or_404 → archive_from_run → save
  └─ 返回 dispatched / failed
模块底部：A2AHandoffService.register_handler("note_archiver", _handle_note_archiver)
```

## 核心概念

| 东西 | 说明 |
| --- | --- |
| `HandoffHandler` | `Callable[[Session, A2AEnvelope, dict], dict]` |
| `_handlers` 类变量 | `dict[str, HandoffHandler]`，`register_handler(agent_name, handler)` 往里放 |
| `_handle_note_archiver(db, envelope, context)` | 真正的笔记归档执行体 |
| `context["state"]` | 评分完成后完整 state（最完整数据源，优先用） |
| `envelope.payload["run_id"]` | 信封里带的任务号（state 不可用时兜底） |
| `context["user_id"]` | 必填，缺了 `ValueError("缺少 user_id，无法生成学习笔记")` |

## 流程与对比

**`_handle_note_archiver` 的两条路径**

```
def _handle_note_archiver(db, envelope, context):
    user_id = context.get("user_id")
    if user_id is None: raise ValueError("缺少 user_id，无法生成学习笔记")
    state = context.get("state")
    if isinstance(state, dict) and state:
        archive = NoteArchiveService(db).archive_from_state(int(user_id), state)
        return NoteService(db).save_learning_quiz_note(
            user_id=int(user_id), session_id=int(state["session_id"]),
            source_run_id=str(state["run_id"]), archive=archive)
    run_id = envelope.payload.get("run_id") if isinstance(envelope.payload, dict) else None
    if run_id:
        run = WorkflowRunService.get_run_or_404(db, int(user_id), str(run_id))
        archive = NoteArchiveService(db).archive_from_run(int(user_id), run.run_id)
        return NoteService(db).save_learning_quiz_note(
            user_id=int(user_id), session_id=run.session_id,
            source_run_id=run.run_id, archive=archive)
    raise ValueError("缺少学习测评 state，无法生成学习笔记")
```

**两条路径对比**

| 路径 | 数据来源 | 特点 |
| --- | --- | --- |
| 有 `context["state"]` | 提交答案后用内存里的 `state` 直接传进来 | 数据最新（含刚算出的 weaknesses/review），省一次查库；授权校验由 `archive_from_state` 的 403 补上 |
| 只有 `run_id` | `workflow_runs.state_json` | 适合在另一个进程/后台只拿到信封的场景；走 `archive_from_run` 重新查库 |

**注册（模块底部立即执行）**

```python
A2AHandoffService.register_handler(NOTE_ARCHIVER_AGENT, _handle_note_archiver)
```

- 被 import 一次即注册；之后 `dispatch` 里 `_handlers.get("note_archiver")` 才可能非空。
- 以后加新下游（例如 `review_planner`）只需写 handler + `register_handler`，主流程不改。

## 常见误区

- **以为 `dispatch` 返回 `dispatched` 就说明笔记已保存**：返回的 `data` 才是 `save_learning_quiz_note` 的 `_to_dict` 结果；在后台任务模式下结果只被 `print`，前端拿不到。
- **把 `user_id` 放进 state 里而不是 context**：handler 首先 `context.get("user_id")`，没给就抛。
- **`context["state"]` 传空 dict 时不回退**：代码 `if isinstance(state, dict) and state:` 空 dict 会走 `run_id` 兜底。
- **记不清 `session_id` 从哪来**：state 兜底路径用 `int(state["session_id"])`，`run_id` 路径用 `run.session_id`。

## 自测（带答案）

1. **`_handle_note_archiver` 缺少 `user_id` 会怎样？**
   答：`context.get("user_id") is None` → `raise ValueError("缺少 user_id，无法生成学习笔记")` → `dispatch` 捕获后返回 `failed`。
2. **两条取数据路径分别调用哪个方法？**
   答：有 state → `archive_from_state(user_id, state)`；无 state 但有 `payload["run_id"]` → `get_run_or_404` + `archive_from_run(user_id, run_id)`。
3. **handler 在哪里注册？**
   答：模块底部 `A2AHandoffService.register_handler(NOTE_ARCHIVER_AGENT, _handle_note_archiver)`。
4. **handler 抛异常时 `dispatch` 返回什么？**
   答：`{"status":"failed","next_agent":"note_archiver","reason":"目标 Agent 执行失败: …"}`。
5. **为什么 `context` 传的是 `{"state": state, "user_id": user_id}`？**
   答：state 是刚评分完的最新结果，直接给 handler 用既省一次查库又保证是最新数据；user_id 用于鉴权与归属。

## 面试题

**Q：为什么 handler 注册表要用类变量 `_handlers` 而不是在 `dispatch` 里 if/elif？**

A：开闭原则。新增下游只加 handler + 注册；`dispatch` 的骨架（校验→裁决→找处理器→执行→封装结果）不用动。if/elif 每加一个都要改主流程，越改越脆。

**Q：为什么同时保留「state 传入」和「run_id 回查」两条路径？**

A：调用场景不同。提交答案后手里有完整 state，直接传进去最快、最新；如果派发被放到独立任务/异步消息里，只有信封的 `payload.run_id` 可用，就用 run_id 从库里取 state。两条路共享同一个 `NoteArchiveService` 的归档逻辑。
