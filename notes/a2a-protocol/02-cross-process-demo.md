# 跨进程 A2A 演示：两个服务、一个客户端、一套信封

## 一句话说清

一套能跑起来的 A2A 最小系统 = 两个独立进程的 Agent 服务（8001 出题、8002 评分）+ 一个控制台客户端，三者之间只通过 HTTP 传标准信封，不互相 import 对方的业务函数。

## 要解决的问题

1. 「物理隔离，逻辑协同」在代码里长什么样？
2. 客户端如何在「无题 → 出题 → 有题 → 评分 → 重置」之间循环？
3. 出题 Agent 如何区分「知识点不明确」和「出题成功」？
4. 评分 Agent 的 confidence 从哪来？
5. 这个演示留下了哪些没接上的线？

## 知识地图

```
agents_core.py（业务核心，不含网络）
  SimpleState(TypedDict) / Envelope(TypedDict) / make_envelope()
  quiz_node → quiz_app    eval_node → eval_app
  call_quiz_agent(user_input, run_id) -> Envelope
  call_eval_agent(quiz_payload, user_answer, run_id) -> Envelope
        ↑ import                          ↑ import
quiz_agent_server.py :8001         eval_agent_server.py :8002
  GET /agent-info  POST /tasks       GET /agent-info  POST /tasks
        ↑ HTTP POST                       ↑ HTTP POST
              client_demo.py（run_id + current_quiz_envelope 主循环）
```

## 核心概念

| 概念 | 说明 |
| --- | --- |
| 物理隔离 | 两个独立进程、各占端口（8001 / 8002），可单独扩容、独立部署升级 |
| 逻辑协同 | 出题 → 评分配合完成一次测验闭环 |
| Envelope（TypedDict，9 字段） | message_id / run_id / from_agent / to_agent / schema_version / payload_type / payload / next_hint / confidence |
| make_envelope | message_id = `msg_` + uuid4 hex 前 12 位；schema_version `"1.0"`；next_hint 默认设为 to_agent |
| SimpleState | user_input / user_answer / payload / next_hint，两个小图共享的输入结构 |
| `_looks_like_no_topic` | 长度 < 2 或含问候词（你好/在吗/hi/hello…）→ 判定为无效知识点 |
| `safe_json_parse` | 去掉 ```json 围栏再 `json.loads`，失败返回 None |
| `/agent-info` | 能力发现接口：返回 name / description / endpoint |
| `/tasks` | 真正的调用端：POST 请求体即业务入参 |

## 流程与对比

**1. 出题节点 quiz_node**

```python
def quiz_node(state: SimpleState) -> dict:
    user_input = (state.get("user_input") or "").strip()
    if not user_input or _looks_like_no_topic(user_input):
        return {"payload": {"need_topic": True}, "next_hint": None}
    resp = llm.invoke(...)   # 要求严格 JSON: {"question": "...", "reference_answer": "..."}
    payload = safe_json_parse(resp.content)
    if payload is None or "question" not in payload:
        payload = {"need_topic": True}
    return {"payload": payload,
            "next_hint": "learning_evaluator" if "question" in payload else None}
```

先做确定性规则（空/太短/问候词）再做 LLM 判断：这些一眼就不是知识点的输入，不必浪费一次模型调用，也不受模型不稳定影响。

**2. 评分节点 eval_node**

- payload 里没有 question 或缺 reference_answer → 直接返回错误提示，不调 LLM；
- 有题 → 把题目、参考答案、用户回答拼进 prompt，要求返回 `{"score": 80, "weak_points": ["点1"]}`；
- 解析失败兜底 → `{"score": 0, "weak_points": ["LLM 评分结果解析失败"]}`；next_hint 置 None。

**3. 两个对外入口决定信封**

| 入口 | 条件 | to_agent | payload_type | confidence |
| --- | --- | --- | --- | --- |
| `call_quiz_agent` | 知识点不明确 / 解析失败 | `user` | `clarification_request` | 0.4 |
| `call_quiz_agent` | 出题成功 | `eval_agent` | `quiz_result` | 0.9 |
| `call_eval_agent` | 评分完成 | `user` | `eval_result` | `round(score/100, 2)` |

**4. 客户端主循环**

```
current_quiz_envelope = None
while True:
    if current_quiz_envelope is None:            # 出题阶段
        user_input = input(...)                  # "考我 MySQL 索引"
        envelope = POST :8001/tasks {user_input, run_id}
        if payload["status"] == "input_required": 打印提示，继续
        else: current_quiz_envelope = envelope → 打印题目与信封摘要
    else:                                        # 评分阶段
        user_answer = input(...)
        eval_envelope = POST :8002/tasks {quiz_payload, user_answer, run_id}
        打印 score / weak_points → current_quiz_envelope = None
```

- `run_id = f"run_{uuid.uuid4().hex[:8]}"` 整个会话共用，便于日志追踪；
- 状态只靠一个变量 `current_quiz_envelope` 是否为空来切换；
- 评分阶段把上一轮信封的 `payload`（含 question / reference_answer）原样传给 8002。

**物理隔离 vs 单进程函数调用**

| | 跨进程演示 | 同进程逻辑隔离（最终项目） |
| --- | --- | --- |
| 通信 | HTTP POST 到另一个端口 | 进程内函数调用 + Pydantic 模型 |
| 复杂度 | 需要起服务、端口、序列化 | 无额外运维 |
| 适用 | 要独立扩缩容/独立部署的集群 | 单应用里的多个专家 Agent |

## 常见误区

- **以为 next_hint 已经让流程自动接力**：演示里它只是「预留骨架」，真正决定下一轮调用的是 client 里的 if 分支。
- **以为 to_agent 就是下一个要执行的 Agent**：`call_quiz_agent` 成功时 `to_agent="eval_agent"`，但评分是客户端拿到答案之后才发起的，不是服务端自动调的。
- **run_id 每次请求重新生成**：那整条链路就串不起来；正确做法是客户端生成一次，所有请求都带上。
- **JSON 解析失败直接抛异常**：会令整轮对话崩；演示的处理是返回 `need_topic` / 默认 zero score 并让人能重新提问。
- **把 API Key 写进源码**：示例代码里有明文 key 的坏习惯，生产必须走环境变量。

## 自测（带答案）

1. `quiz_agent_server` 和 `eval_agent_server` 各自监听哪个端口，对外暴露哪两个端点？
   答：8001 和 8002；都暴露 `GET /agent-info`（能力发现）与 `POST /tasks`（发起任务）。
2. `call_quiz_agent` 在什么情况下返回 `clarification_request`？confidence 是多少？
   答：知识点为空 / 太短 / 问候词、或 LLM 返回解析不出 question 时；confidence 0.4。
3. `call_eval_agent` 的 confidence 怎么算？
   答：`round(score_result.get("score", 0) / 100, 2)`，是启发式。
4. 客户端怎样判断进入评分阶段？
   答：`current_quiz_envelope is not None`：出题成功则保存信封；评分完成后把它重置为 None。
5. 演示里 `next_hint` 起了什么作用？
   答：没有实际作用，是留给后续接力的骨架（未接电）。

## 面试题

1. **一个最小 A2A 系统要哪些组件？各自职责是什么？**
   答：每个 Agent 一个服务外壳（FastAPI，/agent-info 能力发现 + /tasks 执行任务）、一份共享核心逻辑（节点 + 图 + 信封构造）、一个只做流程控制的客户端（维护 run_id 与当前信封）。业务逻辑与网络层分离，换传输不换核心。
2. **两个 Agent 的网络层应该写什么？核心逻辑写什么？**
   答：网络层只做参数校验、HTTP 路由、返回结果；核心层放节点、状态图、信封构造。示例里 quiz_agent_server/eval_agent_server 只 import `call_quiz_agent` / `call_eval_agent`，不在服务里写业务。
3. **客户端主循环怎样避免「忘了我上一题」？**
   答：用一个变量存上一轮出题信封（含题目与参考答案），只有它为空才去出题；评分完成才清空。run_id 贯穿全程用于追踪。
