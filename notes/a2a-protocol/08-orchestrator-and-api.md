# 从评分到接力：总控、后台任务与接口透传

## 一句话说清

提交答案的接口在评分返回之后调用 `OrchestratorService.dispatch_a2a_handoff(state, user_id, background_tasks)`：没传 background_tasks 就同步派发；传了就把派发挂到后台并立刻返回 pending——接口响应里只透传 `next_agent` 与 `handoff_result`。

## 要解决的问题

1. 评分结束之后，谁负责去触发 A2A 派发？
2. 为什么用 FastAPI 的 `BackgroundTasks`？同步与异步两种路径返回值有什么不同？
3. 响应模型里加了哪两个字段？
4. 旧的 `_resolve_next_agent` 去哪了？

## 知识地图

```
POST /learning-workflows/{run_id}/submit
  → LearningWorkflowService(db).submit_answer(user_id, run_id, answers)
       └─ 返回 state（含 a2a_envelope、completed）
  → OrchestratorService(db).dispatch_a2a_handoff(state, current_user.id, background_tasks)
       ├ background_tasks is None → A2AHandoffService(db).dispatch(envelope, context={state,user_id})
       └ 有 background_tasks → add_task(_dispatch_a2a_handoff_task, state, user_id) → 返回 pending
  → LearningWorkflowSubmitResponse(..., next_agent=handoff_result.get("next_agent"),
                                   handoff_result=handoff_result)
```

## 核心概念

| 概念/字段 | 说明 |
| --- | --- |
| `OrchestratorService.dispatch_a2a_handoff` | 统一触发 A2A 接力；可选后台执行 |
| `BackgroundTasks` | FastAPI 提供的请求后任务机制；add_task 的函数在响应发出后执行 |
| `_dispatch_a2a_handoff_task` | 静态方法：开新 `SessionLocal()` → 递归调 dispatch → finally 关闭会话 |
| `next_agent` | 响应里给前端的提示字段（取自 handoff_result 里的 next_agent） |
| `handoff_result` | 整个派发结果字典：status / next_agent / reason（可选 data） |
| `_resolve_next_agent` | 旧版学习服务里的方法，已注释掉，职责迁到总控与 A2AHandoffService |

## 流程与对比

**`dispatch_a2a_handoff` 的两条路（源码）**

```python
def dispatch_a2a_handoff(self, state, user_id, background_tasks=None):
    if background_tasks is None:
        return A2AHandoffService(self.db).dispatch(
            state.get("a2a_envelope"), context={"state": state, "user_id": user_id})
    envelope = state.get("a2a_envelope") if isinstance(state, dict) else None
    if not isinstance(envelope, dict) or not envelope.get("next_agent"):
        return {"status": "skipped", "next_agent": None, "reason": "没有需要接力的下游 Agent"}
    background_tasks.add_task(self._dispatch_a2a_handoff_task, state, user_id)
    return {"status": "pending", "next_agent": envelope.get("next_agent"),
            "reason": "A2A 接力已提交后台执行"}
```

| | 同步（无 background_tasks） | 后台（有 background_tasks） |
| --- | --- | --- |
| 什么时候用 | 脚本/直接函数调用 | HTTP 接口（提交答案路由） |
| 返回值 | 真实 dispatch 结果（dispatched / pending / failed / skipped / blocked） | 立即返回 `pending`（`next_agent` 取自信封） |
| 响应耗时 | 等 handler 跑完（归档可能慢） | 不等，接口先返回 |

**响应模型新增两字段（schemas/learning_workflow_schemas.py）**

```python
class LearningWorkflowSubmitResponse(BaseModel):
    ...
    next_agent: str | None = Field(default=None, description="A2A 调度器建议的下一个专家 Agent")
    handoff_result: dict[str, Any] = Field(default_factory=dict, description="A2A 统一派发结果")
```

**路由里的调用（routes/learning_workflow_routes.py）**

```python
state = LearningWorkflowService(db).submit_answer(user_id=current_user.id, run_id=run_id, answers=answers)
handoff_result = OrchestratorService(db).dispatch_a2a_handoff(
    state, current_user.id, background_tasks=background_tasks)
data = LearningWorkflowSubmitResponse(
    run_id=state["run_id"], status=state["status"], score=state["score"],
    evaluation=state["evaluation"], weaknesses=state["weaknesses"], review=state["review"],
    next_agent=handoff_result.get("next_agent"), handoff_result=handoff_result)
```

**旧代码的注释（learning_workflow_service.py）**

```python
# 教学保留：旧版在学习服务内解析 A2A 信封并计算 next_agent。
# 该职责已迁移到 OrchestratorService.dispatch_a2a_handoff(...)
# 和 A2AHandoffService.dispatch(...)，避免学习服务承担跨 Agent 调度职责。
```

## 常见误区

- **在路由里直接调 `A2AHandoffService`**：应经总控 `OrchestratorService` 统一入口，以后换策略只改总控。
- **后台任务里复用请求的 db session**：请求结束后 session 会关闭；`_dispatch_a2a_handoff_task` 里用 `SessionLocal()` 新建、finally close。
- **认为响应里 handoff_result 就是最终派发结果**：后台模式下它只是 `{"status":"pending", ...}` 的占位；实际结果只出现在后台日志里（`print`）。
- **旧方法 `_resolve_next_agent` 还留着生效**：它已被注释；若不删会出现两套决策。
- **前端不做判断**：`next_agent` 只是建议，前端负责显示入口、用户点击后才进入下一步（半自动接力）。

## 自测（带答案）

1. 提交答案路由在 submit 之后调用了哪个方法？传了哪些参数？
   答：`OrchestratorService(db).dispatch_a2a_handoff(state, current_user.id, background_tasks=background_tasks)`。
2. 有 background_tasks 时返回值是什么？为什么？
   答：`{"status":"pending","next_agent":<信封建议>,"reason":"A2A 接力已提交后台执行"}`，因为真正派发被 `add_task` 排到响应之后执行。
3. 后台任务函数为什么自己开 `SessionLocal()`？
   答：请求级 db session 在响应结束后会关闭，后台执行时不可复用；新建 session 并在 finally close。
4. 响应模型新增的两个字段？
   答：`next_agent: str | None` 和 `handoff_result: dict[str, Any]`。

## 面试题

1. **为什么把 A2A 派发放在总控而不是学习服务里？**
   答：谁该被接力、派给谁属于跨 Agent 的调度职责；学习服务只该管学习测评内部节点，总控集中调度便于统一策略、后台执行与后续扩展。
2. **FastAPI 的 BackgroundTasks 有什么坑？**
   答：它在响应发送后执行、属于同一进程；不能用请求的 db session（要新建）、失败不会推给客户端（要自己 catch+记日志）、默认不重试、进程重启会丢。重任务一般给独立队列。
3. **如何做到旧客户端不受影响？**
   答：新增字段都是可选的（next_agent 默认 None、handoff_result 默认 {}），原有字段不变；即使不认这两个字段，旧客户端仍能按原样消费响应。
