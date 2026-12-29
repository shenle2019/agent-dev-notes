# 04 完整执行链路：从评分到笔记落库

> **一句话说清**：完整链路是「发起测评 → 出题 → 答题 → 评分 → 产出交接单 → 总控校验派发 → 笔记智能体整理 → 保存笔记 → 返回前端」，失败要记录失败节点与重试次数。

## 要解决的问题

- 每一步谁负责、按什么顺序、数据从哪来到哪去——链路不写清，改造就漏接口。
- 自动触发的时机在哪？——提交答案的接口里，评分完成之后。
- 失败了怎么办？——不能静默，要能看见「卡在哪一步、什么错误、重试过没有」。

## 知识地图

```
POST /learning-workflows/{run_id}/submit
  → LearningWorkflowService.submit_answer()（评分、写回 state、发 A2A 信封）
  → OrchestratorService.dispatch_a2a_handoff(state, user_id, background_tasks)
      → 有 next_agent？→ background_tasks.add_task(...) → 返回 pending
      → 后台：A2AHandoffService.dispatch(envelope, context={state, user_id})
          → 校验 → handler=note_archiver
          → NoteArchiveService.archive_from_state(user_id, state) → 得到 {title, content, tags, metadata}
          → NoteService.save_learning_quiz_note(...) → notes 表新增一行（幂等）
          → 回写 state: note_id / note_status = completed
```

## 核心概念

| 步骤 | 谁做 | 产出 |
| --- | --- | --- |
| 评分 | `learning_workflow_service.submit_answer` + 评分图 | `score` / `evaluation` / `weaknesses` / `review` |
| 产交接单 | 评分节点 `evaluate_answer` | `state["a2a_envelope"]`（`next_agent="note_archiver"` 当有薄弱点） |
| 总控触发 | `OrchestratorService.dispatch_a2a_handoff` | 同步或 `{"status":"pending", "next_agent":"note_archiver", ...}` |
| 校验派发 | `A2AHandoffService.dispatch` | 调 `dispatcher.decide_next_agent`，按注册表找 handler |
| 笔记整理 | `NoteArchiveService` | `title`/`content`/`tags`/`metadata` |
| 保存与回写 | `NoteService.save_learning_quiz_note` | `notes` 行 + `state.note_id` / `note_status` |
| 返回前端 | `submit` 路由 | 响应里带 `next_agent`、`handoff_result` |

## 流程与对比

**正常链路（提交答案这一刻）**

1. 用户提交整套答案；
2. `submit_answer` 读 `state_json`，合并 `answers`，`RetryExecutor.run` 跑评分；
3. 评分节点产出 `a2a_envelope`（有薄弱点 → `next_agent=note_archiver`，`confidence=0.9`）；
4. `submit_answer` 落库 `completed`，返回 state；
5. 路由调用 `dispatch_a2a_handoff(state, user_id, background_tasks)`：有 `next_agent` 就派后台任务，先返回 `pending`；
6. 后台任务：`A2AHandoffService.dispatch` → `decide_next_agent` 通过 → 找到 `note_archiver` 的 handler；
7. `_handle_note_archiver` → `archive_from_state` → 模型写 Markdown；
8. `save_learning_quiz_note` 幂等保存：先查 `(user_id, source_run_id)`，没有就 insert；
9. 回写 `state["note_id"]`、`state["note_status"]="completed"`；
10. 用户在笔记列表看到新笔记。

**失败处理（两层）**

- 请求内失败：`RetryExecutor` 最多 2 次尝试，记 `auto_retry_count` / `last_auto_retry_node`，仍失败 → 业务层 `mark_failed` 写 `status="failed"` / `failed_node` / `last_error`，抛 500。
- 后台派发失败：捕获异常，输出到日志（`[A2A][note_archiver] 执行失败`）；不阻塞提交接口，但也不会自动改变工作流状态。

**与设计的差异（重要）**

- 设计稿里写了「用户点击生成笔记（手动触发）」，但最终后端代码**没有**单独的「生成笔记」路由，前端也**没有**该按钮——只有提交答案后的自动派发（`BackgroundTasks`）。
- 设计稿说「失败处理：记录失败节点和重试次数，支持按节点重试」——代码有 `failed_node` / `last_error` / `auto_retry_count`，但**没有按节点重试的接口**；「重试」目前只在请求内由 `RetryExecutor` 自动进行。
- 设计稿说以 `workflow_runs.state_json` 恢复推进；最终代码是在 `submit_answer` 返回 state 后**直接把 state 传给总控**，并用后台任务派发——不再从数据库重新读一次。

## 常见误区

- **以为用户提交后马上能拿到 `note_id`**：提交接口返回的是 `handoff_result.status = "pending"`；笔记在后台生成，前端需要刷新/轮询笔记列表。
- **以为有「生成笔记」按钮**：设计目标里有，最终代码里没有（可补）。
- **以为后台失败会自动回滚状态**：后台任务失败只打日志，`workflow_runs.status` 不会变——这是待补的观测性缺口。
- **以为「按节点重试」已经可用**：只有请求内的自动重试，没有对外接口。

## 自测（带答案）

1. **提交答案后，是谁把信封交给派发层的？**
   答：`routes/learning_workflow_routes.py` 里的 submit 路由，在 `submit_answer` 之后调用 `OrchestratorService(db).dispatch_a2a_handoff(state, current_user.id, background_tasks=background_tasks)`。
2. **派发是同步还是后台？**
   答：传了 `background_tasks` 就走后台（`add_task`），接口立即返回 `{"status":"pending","next_agent":"note_archiver"}`。
3. **笔记生成后 state 多了哪两个字段？**
   答：`note_id` 和 `note_status="completed"`。
4. **请求内重试最多几次？失败后写哪三个字段？**
   答：`max_attempts=2`（首次 + 重试 1 次）；`mark_failed` 写 `status="failed"`、`failed_node`、`last_error`。
5. **最终代码里有没有「手动生成笔记」的接口？**
   答：没有；只有提交答案后的自动后台派发（前端也没有该按钮）。

## 面试题

**Q：为什么把派发放后台任务，而不是在 submit 里同步等笔记生成完？**

A：笔记生成要调模型，可能几秒到几十秒；同步会让用户提交答案的体验被拖慢，也容易超时失败。提交接口的职责是「评分并给出结论」，笔记是后续任务、解耦出去、失败了也不该让这次提交失败。代价是接口只能返回 `pending`，前端要轮询/刷新看结果。

**Q：后台任务失败后，用户怎么知道？**

A：当前代码只在日志里打 `[A2A][note_archiver] 执行失败`；`workflow_runs.state_json` 没有写 `note_status="failed"`。改进方向：在 handler 失败时把 `note_status="failed"` 和原因回写 state，或给笔记加失败记录；再把后台任务状态落库、前端显示「笔记生成中/失败可重试」。

**Q：这条链路里哪几个组件是可替换的？**

A：信封格式（`A2AEnvelope`）、调度规则（`decide_next_agent` 的白名单/阈值）、派发 handler（在 `A2AHandoffService` 注册）、笔记生成器（`NoteArchiveService`）、存储（`NoteService`）。评分节点只依赖信封契约——替换下游只要换 handler。
