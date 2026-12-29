# 最小闭环的代码实现：state.py → learning.py → service → routes

## 一句话说清

上一节讲的是「两次请求 + 状态表」的设计，这一节把它落成代码：`state.py` 定义状态与状态枚举，`learning.py` 用工厂函数造节点并组装图，`learning_workflow_service.py` 负责建 run、调图、写库、更新消息，`routes` 暴露 `/start`、`/{run_id}/submit`、`/{run_id}`。

## 要解决的问题

1. State 在代码里长什么样？为什么用 Pydantic `BaseModel` 而不是 `TypedDict`？
2. 图里的节点是函数还是工厂？为什么节点要接收 `llm` 与 `db`？
3. 出题的 JSON 解析、题目过滤、score 夹逼写在哪个节点里？
4. `interrupt()` 与 `Command(resume=...)` 的调用链是什么？
5. 一次 `/start` → `/submit` 在服务层分别做了哪些步骤、失败时落到什么状态？

## 知识地图

```
app/agent/workflows/
  state.py        WorkflowStatus 枚举 + LearningWorkflowState（业务字段）
  common.py       extract_json_object / invoke_json / ensure_list
  checkpoint.py   get_workflow_checkpointer()（lru_cache 的 MemorySaver）+ build_thread_config()
  learning.py     4 个节点的工厂函数 + build_learning_graph / build_start_learning_graph / build_submit_learning_answer_graph
app/schemas/learning_workflow_schemas.py   请求/响应模型（字段约束）
app/routes/learning_workflow_routes.py     POST /start · POST /{run_id}/submit · GET /{run_id}
app/services/learning_workflow_service.py  start() / submit_answer() / get_run()
app/services/workflow_run_service.py       create_run / get_run_or_404 / update_run / mark_failed
agent-frontend-project/src/api/learningWorkflow.ts        submitLearningWorkflowAnswers()
agent-frontend-project/src/components/chat/LearningQuizDialog.vue   答题弹窗
```

## 核心概念

| 概念 | 代码里的位置 | 要点 |
| --- | --- | --- |
| `WorkflowStatus` | `state.py:9` | `StrEnum`：`created / generating_quiz / waiting_answer / grading / completed / failed` |
| `LearningWorkflowState` | `state.py:20` | Pydantic `BaseModel`；`run_id` 可空、`user_id`、`session_id`、`request_text`、`provider="deepseek"`、`question_count=5`、`quiz`、`answers`、`evaluation`、`score`、`weaknesses`、`review`、`status=CREATED` |
| 节点工厂 | `learning.py:157/166/187/199/235` | `create_xxx_node()` 返回 `node(state) -> dict`；闭包里携带 `llm`、`db`，便于测试时注入 |
| `invoke_json` | `common.py` | `model.invoke(prompt)` 取 content → `extract_json_object` |
| `ensure_list` | `common.py` | `None → []`；list 原样；其它包成 `[value]` |
| `interrupt` / `Command` | `langgraph.types` | `interrupt(payload)` 暂停并返回 resume 值；`Command(resume=answers)` 继续 |
| `MemorySaver` 单例 | `checkpoint.py` | `@lru_cache(maxsize=1)` 返回进程内同一个 saver；`build_thread_config(run_id)` 给 config |

## 流程与对比

### 1. `state.py`：状态与枚举

```python
class WorkflowStatus(StrEnum):
    CREATED = "created"
    GENERATING_QUIZ = "generating_quiz"
    WAITING_ANSWER = "waiting_answer"
    GRADING = "grading"
    COMPLETED = "completed"
    FAILED = "failed"

class LearningWorkflowState(BaseModel):
    run_id: str | None = None
    user_id: int
    session_id: int
    request_text: str
    provider: str = "deepseek"
    question_count: int | None = 5
    quiz: dict[str, Any] = {}
    answers: list[dict[str, Any]] = []
    evaluation: dict[str, Any] = {}
    score: int = 0
    weaknesses: list[str] = []
    review: str = ""
    status: WorkflowStatus = WorkflowStatus.CREATED
```

- 枚举类把「状态」收敛成有限取值，避免手写字符串拼错。
- 用 Pydantic：字段有类型与默认值，`state["status"]` 读写不易写错；传 dict 进图时 LangGraph 会按模型校验/转换。

### 2. `common.py` 与 `checkpoint.py`：公共工具

```python
def extract_json_object(text: str) -> dict:
    content = (text or "").strip()
    content = re.sub(r"^```(?:json)?\s*", "", content)
    content = re.sub(r"\s*```$", "", content).strip()
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        match = re.search(r"\{[\s\S]*\}", content)
        if not match:
            raise
        return json.loads(match.group(0))
```

`invoke_json(llm, prompt, provider="deepseek")` 用 `llm or get_chat_model(provider)` 调 `model.invoke(prompt)`，把 `response.content` 交给 `extract_json_object`。这里的容错正是模型输出不纯 JSON 时的第一道防线（剥 ```json 围栏 + 正则兜底）。

```python
@lru_cache(maxsize=1)
def get_workflow_checkpointer() -> MemorySaver:
    return MemorySaver()

def build_thread_config(thread_id: str) -> dict:
    return {"configurable": {"thread_id": thread_id}}
```

### 3. `learning.py`：四个节点的工厂

| 节点（工厂函数） | 返回的更新 | 说明 |
| --- | --- | --- |
| `create_prepare_learning_context_node` | `{"status": "generating_quiz"}` | 准备上下文（当前实现很薄，只改状态） |
| `create_generate_quiz_node(llm, db)` | `{"quiz": quiz, "status": "waiting_answer"}` | `invoke_json(llm, _build_dynamic_quiz_prompt(state, db))`；`questions` 用 `ensure_list(data.get("questions"))`，并过滤 `_is_valid_question`（题型只留 `radio` / `checkbox` / `textarea`）；`quiz = {title, description, question_count: len(questions), questions}` |
| `create_wait_user_answer_node` | `{"answers": ensure_list(answers), "status": "grading"}` | `answers = interrupt({"quiz": _state_get(state, "quiz", {})})` 暂停等答案 |
| `create_evaluate_and_review_node(llm, db)` | `evaluation / score / weaknesses / review / a2a_envelope / status=completed` | `invoke_json(llm, _build_dynamic_evaluation_prompt(state, db))`；`score = int(data.get("score") or 0)` 后 `max(0, min(score, 100))`；`weaknesses` 过滤空串；`evaluation={"score": score, "items": ensure_list(data.get("items"))}`；`review = display_text or review or 默认` |
| `create_finalize_learning_result_node` | `{"status": "completed"}` | 收尾 |

评分节点还顺手构造 A2A 信封：`from_agent="learning_evaluator"`、`payload_type="weak_points"`、`next_agent="note_archiver" if weaknesses else None`、`confidence = 0.9 / 0.4` —— 这是后面 A2A 接力章铺的接口。

### 4. 三张图的编译

```python
# 完整图（单图 + 中断，当前主实现）
def build_learning_graph(llm=None, checkpointer=None, db=None):
    builder = StateGraph(LearningWorkflowState)
    builder.add_node("generate_quiz", create_generate_quiz_node(llm, db))
    builder.add_node("wait_user_answer", create_wait_user_answer_node())
    builder.add_node("evaluate_answer", create_evaluate_and_review_node(llm, db))
    builder.add_node("finalize_result", create_finalize_learning_result_node())
    builder.set_entry_point("generate_quiz")
    builder.add_edge("generate_quiz", "wait_user_answer")
    builder.add_edge("wait_user_answer", "evaluate_answer")
    builder.add_edge("evaluate_answer", "finalize_result")
    builder.add_edge("finalize_result", END)
    return builder.compile(checkpointer=checkpointer)
```

- `build_start_learning_graph`：`prepare_learning_context → generate_quiz → END`（两张子图方案里的启动图，仍保留）。
- `build_submit_learning_answer_graph`：只有 `evaluate_and_review → END`（两张子图方案里的提交图）。
- **本章的演进点**：仓库里最终启用的是「单图 + `interrupt()`」——`generate_quiz` 跑完到 `wait_user_answer` 停下，checkpointer 存快照；用户提交后从同一个 `thread_id` 带 `Command(resume=answers)` 回来继续 `evaluate_answer → finalize_result`。

### 5. `learning_workflow_service.py`：服务的两条主链

**`start(user_id, session_id, request_text, question_count, provider)`（第 119 行起）**

1. `SessionService.get_session_or_404(db, user_id, session_id, session_model=0)` —— 必须是学习模式会话。
2. `run_id = uuid.uuid4().hex`；组装 `state`（`status="created"`）。
3. `WorkflowRunService.create_run(..., workflow_type=LEARNING_WORKFLOW_TYPE, status="created", state=state, run_id=run_id)`。
4. `RetryExecutor.run(state=state, node_name="generate_quiz", operation=lambda: self._generate_quiz_state(run.run_id, state))` —— 带重试执行图。
5. 异常 → `WorkflowRunService.mark_failed(...)` + `raise_error(code=500, message=f"生成学习题目失败: {exc}")`。
6. 成功 → `WorkflowRunService.update_run(self.db, run, "waiting_answer", final_state)`。
7. `_create_learning_message(..., request_id=f"{run.run_id}:quiz", response_text="已完成出题，请完成后提交答案。", response_payload={"type": "learning_quiz", "version": 1, "run_id": ..., "status": "waiting_answer", "quiz": quiz})` —— 把题卷写进聊天消息，前端靠它渲染答题卡片。
8. 返回 `final_state`（含 run_id / quiz / status）。

**`submit_answer(user_id, run_id, answers)`（第 183 行起）**

1. `WorkflowRunService.get_run_or_404(db, user_id, run_id)`；校验 `run.workflow_type == LEARNING_WORKFLOW_TYPE`；校验 `run.status == "waiting_answer"`（否则 400「当前工作流不可提交答案」）。
2. `state = dict(run.state_json)`；合并 `answers`；`status="grading"`；`update_run(..., "grading", state)`。
3. `RetryExecutor.run(..., node_name="evaluate_answer", operation=lambda: self._evaluate_answer_state(run.run_id, answers))`。
4. 异常 → `mark_failed` + `raise_error(500, "学习答案评分失败: ...")`。
5. 成功 → `response_text = display_text or review or 默认`；`update_run(..., "completed", final_state)`。
6. `_update_learning_message(...)` 把原来那条出题消息改写成点评文本，`response_payload=None`（答题卡片消失）。
7. 返回 `final_state`。

**两个内部方法**

```python
def _generate_quiz_state(self, run_id, state):
    graph = build_learning_graph(self.llm, checkpointer=get_workflow_checkpointer(), db=self.db)
    config = build_thread_config(run_id)
    graph.invoke(state, config=config)
    return self._plain_state(graph.get_state(config).values)

def _evaluate_answer_state(self, run_id, answers):
    graph = build_learning_graph(self.llm, checkpointer=get_workflow_checkpointer(), db=self.db)
    config = build_thread_config(run_id)
    final_state = graph.invoke(Command(resume=answers), config=config)
    return self._plain_state(final_state)
```

- 两次用的是**同一个 checkpointer** 和**同一个 `thread_id=run_id`**：第一次 `invoke(state, config)` 会在 `interrupt()` 处暂停并存快照；第二次 `Command(resume=answers)` 让暂停的 `wait_user_answer` 拿到答案继续。
- `_plain_state` 把 Pydantic / 状态的返回值转回纯 dict（`dict(state)` 或按 `model_dump` 处理）。

### 6. `workflow_run_service.py`：状态表的 CRUD

- `create_run(db, user_id, session_id, workflow_type, status, state, run_id=None)`：`run_id or uuid.uuid4().hex`，`db.add / commit / refresh`。
- `get_run_or_404(db, user_id, run_id)`：`WHERE run_id AND user_id`，找不到 → `raise_error(404, "工作流记录不存在")`。
- `update_run(db, run, status, state)` / `mark_failed(db, run, state, node, error)`：更新 `status`、`state_json`，失败时记 `error_message`。

### 7. `routes`：三个接口

| 接口 | 处理 | 备注 |
| --- | --- | --- |
| `POST /start` | `LearningWorkflowService(db).start(...)` → `LearningWorkflowStartResponse(run_id, status, quiz)` | 注释写明「教学保留入口；前端主流程推荐通过 `/agent/tasks/start` 进入学习测评」 |
| `POST /{run_id}/submit` | `submit_answer(...)` → `OrchestratorService(db).dispatch_a2a_handoff(state, current_user.id, background_tasks)` → `LearningWorkflowSubmitResponse(run_id, status, score, evaluation, weaknesses, review, next_agent, handoff_result)` | `run_id` 是 `Path(min_length=1, max_length=64)`；提交后由总控决定是否派发给笔记归档 Agent |
| `GET /{run_id}` | `get_run(user_id, run_id)` → `LearningWorkflowDetailResponse(run_id, status, state)` | 刷新后按 run_id 恢复状态 |

### 8. `schemas`：字段级的约束写在哪

| 模型 | 约束 |
| --- | --- |
| `LearningWorkflowStartRequest` | `session_id > 0`；`request_text` 1–2000 字；`question_count` 默认 5、`ge=1`；`provider` 默认 deepseek、≤32 |
| `LearningAnswerItem` | `question_id` 1–64；`value: Any` |
| `LearningWorkflowSubmitRequest` | `answers` `min_length=1` |
| `LearningWorkflowStartResponse` | `run_id`、`status`、`quiz` |
| `LearningWorkflowSubmitResponse` | `run_id`、`status`、`score`、`evaluation`、`weaknesses`、`review`、`next_agent?`、`handoff_result` |
| `LearningWorkflowDetailResponse` | `run_id`、`status`、`state` |

### 9. 前端怎么接

- `src/api/learningWorkflow.ts`：`submitLearningWorkflowAnswers(runId, answers)` → `POST /learning-workflows/${runId}/submit`，body `{ answers }`，取 `data.data` 返回。
- `src/components/chat/LearningQuizDialog.vue`：拿到出题消息里的 `quiz` 渲染表单（题型 radio / checkbox / textarea，和 `_is_valid_question` 的白名单一一对应），用户作答后调上面的 API，把 `score / review / weaknesses` 展示出来。

## 常见误区

- **认为这就是「最终版」**：`build_start_learning_graph` / `build_submit_learning_answer_graph` 还留着，但主链路已切到 `build_learning_graph`（单图 interrupt）；别把两套搞混。
- **`MemorySaver` 当持久化**：它只是进程内内存，重启丢；`workflow_runs.state_json` 才是数据库里的状态。
- **`Command(resume=answers)` 写成普通 `invoke(state)`**：不进中断节点，`wait_user_answer` 不会被恢复。
- **`thread_id` 用新建的 uuid**：两次调用不是同一线程，`Command(resume)` 找不到暂停点。
- **忘记 `get_state(config).values`**：`graph.invoke(...)` 在 interrupt 时返回的是中断信息；要读暂停后的完整状态得 `graph.get_state(config).values`。
- **节点闭包把 `llm` 写死**：工厂参数就是为了测试时能注入 stub。
- **`score` 不夹逼**：模型给 120 分就直接传到前端，必须 `max(0, min(score, 100))`。

## 自测（带答案）

1. `LearningWorkflowState` 的 `status` 有哪些取值？初始值是什么？
   答：`created / generating_quiz / waiting_answer / grading / completed / failed`，初始 `created`。
2. 出题节点怎么保证只留下前端能渲染的题？
   答：`questions = [item for item in ensure_list(data.get("questions")) if isinstance(item, dict) and _is_valid_question(item)]`；`_is_valid_question` 只认 `radio` / `checkbox` / `textarea`。
3. `wait_user_answer` 节点怎么暂停、怎么恢复？
   答：节点内 `answers = interrupt({"quiz": ...})` 暂停并保存快照；`start` 调 `build_learning_graph(...)` 后 `graph.invoke(state, config)` 停在 interrupt；提交时 `graph.invoke(Command(resume=answers), config)` 用同一 `thread_id` 继续，`interrupt()` 返回 resume 的答案，节点返回 `{"answers": ..., "status": "grading"}`。
4. `start` 失败和 `submit_answer` 失败分别会把状态标成什么？
   答：`mark_failed(self.db, run, state, "generate_quiz", str(exc))` 或 `"evaluate_answer"`，然后抛 500（「生成学习题目失败」/「学习答案评分失败」）。
5. 提交接口做完 `submit_answer` 之后还做了什么？
   答：调 `OrchestratorService(db).dispatch_a2a_handoff(state, current_user.id, background_tasks=...)`，在响应里带 `next_agent`、`handoff_result`，决定是否把薄弱点派给笔记归档 Agent。
6. 前端凭什么知道要弹答题框？
   答：出题服务 `_create_learning_message` 写入的聊天消息 `response_payload={"type": "learning_quiz", "run_id": ..., "status": "waiting_answer", "quiz": ...}`；`LearningQuizDialog.vue` 据此渲染表单，类型白名单与后端 `_is_valid_question` 一致。

## 面试题

1. **照这个仓库讲一遍「LangGraph 在这个学习工作流里怎么用」？**
   答：`LearningWorkflowState`（Pydantic）定义状态与枚举；`learning.py` 的工厂函数造四个节点 `generate_quiz → wait_user_answer → evaluate_answer → finalize_result`，`wait_user_answer` 用 `interrupt()` 暂停；编译时 `builder.compile(checkpointer=MemorySaver 单例)`。服务层 `start` 建 `workflow_runs` 记录（created）→ `graph.invoke(state, config)` 让图停在 interrupt → 把 `waiting_answer` + 出题 quiz 写回库与聊天消息；`submit_answer` 校验状态 → `graph.invoke(Command(resume=answers), config)` 续跑到 completed → 更新消息为点评 → 返回 score/evaluation/weaknesses/review。路由三件套是 `/start`、`/{run_id}/submit`、`/{run_id}`。
2. **为什么节点要写成 `create_xxx_node(llm, db)` 返回闭包，而不是直接 def 一个节点？**
   答：把 LLM 客户端和 db 会话在编译时注入，既方便在服务层替换不同 provider，也让测试能传 fake llm / 内存 db；节点保持纯函数式 `state -> dict`，好断言。
3. **`start` 为什么先 `create_run` 再 `invoke`？图失败怎么办？**
   答：先建 `created` 记录，出题失败时可以 `mark_failed` 把错误写进同一条记录并抛 500，状态可追溯；成功后 `update_run` 改 `waiting_answer`。若先 invoke 后建库，失败就没有记录可查。
