# 11 总控派发与路由：OrchestratorService 代码

> **一句话说清**：`dispatch_a2a_handoff(state, user_id, background_tasks=None)` 是总控的派发入口：无 `background_tasks` 同步派发；有则用 `BackgroundTasks.add_task` 挂后台并先返回 `pending`。同一类里还有 `route()` 的三级路由（关键词 → 语义 → 兜底聊天）。

## 要解决的问题

- 提交答案的接口不能让用户等笔记生成完（模型调用慢，还容易超时）→ 用后台任务。
- 后台任务里不能复用请求的 db session（请求结束就关了）→ `SessionLocal()` 新建一个、finally 关掉。
- 一个请求既要路由（走聊天还是工作流）又要触发派发 → 统一放在总控。

## 知识地图

```
OrchestratorService
├─ start_task(...)                 # 收到任务：route()→ 工作流 / 流式聊天
├─ route(agent_name, request_text) # 关键词快筛 → 语义兜底 → 默认聊天
├─ dispatch_a2a_handoff(state, user_id, background_tasks=None)
│    ├─ 无 background_tasks → A2AHandoffService(self.db).dispatch(envelope, context={state,user_id})
│    └─ 有 → 无 next_agent 则 skipped；否则 add_task(_dispatch_a2a_handoff_task, state, user_id) → pending
└─ _dispatch_a2a_handoff_task(state, user_id)  # SessionLocal() 新会话，try/except/finally close
```

## 核心概念

**`dispatch_a2a_handoff`（第 110–139 行）**

```python
def dispatch_a2a_handoff(self, state, user_id, background_tasks=None):
    if background_tasks is None:
        return A2AHandoffService(self.db).dispatch(
            state.get("a2a_envelope"),
            context={"state": state, "user_id": user_id},
        )
    envelope = state.get("a2a_envelope") if isinstance(state, dict) else None
    if not isinstance(envelope, dict) or not envelope.get("next_agent"):
        return {"status": "skipped", "next_agent": None, "reason": "没有需要接力的下游 Agent"}
    background_tasks.add_task(self._dispatch_a2a_handoff_task, state, user_id)
    return {"status": "pending", "next_agent": envelope.get("next_agent"),
            "reason": "A2A 接力已提交后台执行"}
```

**后台任务函数（第 131–139 行）**

```python
@staticmethod
def _dispatch_a2a_handoff_task(state, user_id):
    db = SessionLocal()
    try:
        result = OrchestratorService(db).dispatch_a2a_handoff(state, user_id)
        print(f"[Orchestrator][A2A] 后台接力结束：run_id=..., next_agent=..., status=...")
    except Exception as exc:
        print(f"[Orchestrator][A2A] 后台接力异常：run_id=..., error={exc}")
    finally:
        db.close()
```

**`route()` 的三级路由（第 141–170 行）**

| 顺序 | 条件 | 结果 |
| --- | --- | --- |
| 0 | `agent_name` 为空 | `chat`（未指定智能体，用通用聊天） |
| 0' | `agent_name not in AGENT_CONFIG` | `raise_error(400, "未知智能体")` |
| 0'' | 没有对应的 `WORKFLOW_ROUTE_RULES` | `chat`（该智能体未配置工作流） |
| 1 | `_keyword_hit(request_text, rule.required_keywords)` | `workflow`（关键词快筛命中） |
| 2 | `classify_intent(...)` 的 label == workflow_type（阈值 0.5） | `workflow`（语义确认命中） |
| 3 | 都不中 | `chat`（关键词和语义均未命中） |

**`WORKFLOW_ROUTE_RULES`**：`QUIZ_AGENT = "quiz_generate_workflow"`；`required_keywords = ("题","题目","出题","刷题","练习","测验","测评","小测","面试题")`；`intent_examples` 四条（「帮我生成一套学习测评」「我想做个测试」「来个随堂小考」「检测一下我对这个知识点的掌握情况」）；`threshold=0.5`。

## 流程与对比

**`start_task` 的两条出口**

```
route 命中 learning_quiz
  → LearningWorkflowService(self.db).start(user_id, session_id, request_text, question_count, provider)
  → 返回 {"route_type":"workflow","target_agent":"quiz_generate_workflow","workflow_type":"learning_quiz",
          "run_id":…,"status":…,"data":{"quiz":…}}
route 未命中
  → StreamChatService.stream_chat(db, user_id, session_id, session_model, request_text,
                                  select_model, provider, agent_name, scene)
  → StreamingResponse（SSE）
```

**提交路由中的调用点**

```python
state = LearningWorkflowService(db).submit_answer(user_id=..., run_id=..., answers=answers)
handoff_result = OrchestratorService(db).dispatch_a2a_handoff(state, current_user.id, background_tasks=background_tasks)
# 响应里带 next_agent=handoff_result.get("next_agent")、handoff_result=handoff_result
```

**同步 vs 后台**

| | 同步（`background_tasks is None`） | 后台（传入 `background_tasks`） |
| --- | --- | --- |
| 返回 | `dispatched`/`pending`/`failed`/… 完整结果 | 立即 `pending` |
| 执行时机 | 调用栈内马上执行 handler | FastAPI 在响应发出后执行 `add_task` |
| 异常 | 被 `A2AHandoffService.dispatch` 捕获为 `failed` | `_dispatch_a2a_handoff_task` 内 catch 后仅 print |
| 数据库 session | 复用 `self.db` | 新的 `SessionLocal()`，`finally db.close()` |

## 常见误区

- **以为后台任务的 `pending` 表示已成功**：`pending` 只表示「已提交后台执行」；结果需要看日志或笔记表。
- **后台任务里复用 `self.db`**：请求 session 已关闭；必须 `SessionLocal()` 新建，并 `finally` 关闭。
- **以为没有 `next_agent` 会走 dispatcher 再判一次**：后台分支提前 `if not envelope.get("next_agent") → skipped`，因此 `blocked`（如 confidence 低但 next_agent 还在）仍会进后台、由 dispatch 拦截。
- **忘记 `agent_name` 为空默认走聊天**：`route()` 第一行直接返回 chat，不走规则。

## 自测（带答案）

1. **不传 `background_tasks` 时 `dispatch_a2a_handoff` 做什么？**
   答：同步调用 `A2AHandoffService(self.db).dispatch(state.get("a2a_envelope"), context={"state": state, "user_id": user_id})`，返回其结果。
2. **传 `background_tasks` 但信封没有 `next_agent` 返回什么？**
   答：`{"status":"skipped","next_agent":None,"reason":"没有需要接力的下游 Agent"}`。
3. **后台任务函数为什么用 `SessionLocal()`？**
   答：FastAPI 的请求级 session 已随请求结束关闭；后台任务需要自己的 session，并要在 finally 里 close。
4. **`route()` 中 `agent_name` 不在 `AGENT_CONFIG` 会怎样？**
   答：`raise_error(400, "未知智能体", detail={"agent_name": ...})`。
5. **`WORKFLOW_ROUTE_RULES` 的 threshold 默认值？**
   答：0.5。

## 面试题

**Q：FastAPI 的 `BackgroundTasks` 和 `asyncio.create_task` / 线程池有什么区别？**

A：`BackgroundTasks` 是 FastAPI 提供的「响应返回后执行」的钩子，同步函数会放到线程池执行；它跟请求生命周期绑定，进程重启会丢任务（不是持久队列）。若要求至少一次执行、跨重启可靠，就需要引入真正的任务队列（Celery/RQ/自建表）——这是当前实现的局限。

**Q：为什么后台分支先用 `envelope.get("next_agent")` 预判，而不直接 add_task 然后再判？**

A：没有下一步时没必要排一个后台任务（省一次调度与日志）。预判让接口立刻能返回 `skipped`，语义清晰。

**Q：`route()` 为什么要「关键词 → 语义 → 兜底聊天」三级？**

A：关键词快筛命中率高且不用加载语义模型，最快最省；未命中关键词时，语义判断能接住「换个说法」的明确意图；都不命中就走通用聊天兜底，保证请求永远有响应（而不是 400）。
