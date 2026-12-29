# -*- coding: utf-8 -*-
"""生成 notes/a2a-protocol/ 主题笔记（9 篇 + README）。"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "notes" / "a2a-protocol"
D.mkdir(parents=True, exist_ok=True)

NOTES = {}

NOTES["01-why-a2a.md"] = r'''# 为什么需要 A2A：多智能体协作的必然选择

## 一句话说清

多个 Agent 各管一摊时，真正的障碍不是能力而是协作割裂：格式不匹配、调度缺失、没有运行保障。A2A 协议用统一的信封、集中的路由和可校验的接力，让上下游能够直接对话。

## 要解决的问题

1. 多智能体协作为什么会「各说各话」？
2. A2A 协议（Agent-to-Agent）到底定义了什么？
3. 信封、路由、接力三大机制各解决哪个痛点？
4. 什么情况下**不需要** A2A，避免过度设计？

## 知识地图

```
四个角色一条链路：A 意图拆解 → B 查知识库/计算 → C 组织回复 → D 归档触发下游
        ↓ 一旦串联
三类割裂：格式不匹配（A 出自由文本，B 要 JSON）
          调度缺失（B 算完不知道找谁）
          运行保障缺失（没有统一格式、上下游兼容约定）
        ↓  A2A 协议
三大机制：统一消息信封 → 清晰路由分发 → 全链路安全接力
        ↓
什么时候不需要：单 Agent 够用 / 无跨角色数据依赖 / 原型验证期
```

## 核心概念

| 概念 | 含义 |
| --- | --- |
| A2A（Agent-to-Agent） | 一套面向多智能体协作的通信协议，用标准化的交互规则让各司其职的 Agent 可靠地交换数据和任务 |
| 四个角色 | A 解析用户意图；B 对接知识库做计算；C 组织自然语言回复；D 归档并触发后续流程 |
| 协作割裂 | 每个 Agent 单独跑都没问题，串起来就出问题 |
| 统一消息信封 | 规定消息长什么样：谁发的、什么类型、负载是什么、下一步建议去哪、可信度多少 |
| 路由分发 | 把「该交给谁」集中管理，新增 Agent 不改旧代码 |
| 安全接力 | 白名单防越权、置信度熔断防低质量结果向下游扩散 |
| 置信度 confidence | 0~1 的数值，用来决定这条结果是否值得继续流转 |

每个 Agent 只聚焦单一环节：Prompt 指令精炼、职责边界清晰、架构易维护，才能构成高效的流水线式智能协作。

## 流程与对比

**一封信封长什么样（运行时刻）**

```json
{
  "from_agent": "agent_b",
  "to_agent": "agent_c",
  "payload_type": "processing_result",
  "payload": {"status": "success", "key_findings": ["数据项1异常", "数据项2符合预期"]},
  "next_hint": "agent_c",
  "confidence": 0.92
}
```

- `payload` 只封装业务数据，保持通信纯粹；
- `next_hint` 携带下一步协作建议，赋予系统动态接力能力；
- `confidence` 量化结果可信度，是「要不要继续往下走」的阈值依据。

**有协议 vs 没有协议**

| 维度 | 各说各话 | A2A 协议之后 |
| --- | --- | --- |
| 消息格式 | 每种 Agent 输出自己一套 | 统一信封，上下游直接消费，不用写胶水代码 |
| 流转路径 | 硬编码调用链 | 路由集中管理，新增 Agent 不改旧代码 |
| 安全边界 | 没有约束，随便往下传 | 白名单防越权 + 置信度熔断防扩散 |

**什么时候不需要 A2A**

| 场景 | 理由 |
| --- | --- |
| 单一 Agent 足够用 | 硬拆只会增加复杂度 |
| 无跨角色数据流转 | 各任务互相独立，简单路由即可 |
| 原型验证阶段 | MVP 先跑通，再谈架构优雅 |

判断准则：只有当出现「**Agent A 的产出必须成为 Agent B 的输入**」这种硬依赖链路时，A2A 才开始变得必要。

## 常见误区

- **以为 A2A 是传输协议**：它规范的是消息的格式与流转契约；同一进程里函数调用/Pydantic 也能实现 A2A（项目最终就选了逻辑隔离）。
- **一上来就上多进程微服务**：物理隔离解决的是扩缩容与部署边界，不是协作本身；复杂度却会翻倍。
- **把 confidence 当准确率**：它是系统内部用来熔断的启发式分数（演示代码里直接拿 `score / 100` 当置信度），不是校准过的概率。
- **所有系统都值得 A2A**：单 Agent 够用、没有上下游数据依赖的场景，协议只是负担。

## 自测（带答案）

1. 多智能体协作中的「割裂」具体指哪三类问题？
   答：格式不匹配（A 输出自由文本，B 期望 JSON）、调度逻辑缺失（B 算完不知道下一个找谁）、缺乏运行保障（没有统一格式和上下游兼容保障）。
2. A2A 协议的三大机制分别是什么？
   答：统一消息信封（标准化封装）、清晰路由分发（集中调度管理）、全链路安全接力（白名单 + 置信度熔断）。
3. 什么情况下不需要 A2A？
   答：单 Agent 足够用；无跨角色数据流转；原型验证阶段优先跑通。
4. 一封信封的 payload 和 next_hint 各承担什么职责？
   答：payload 只装业务数据，保持通信纯粹；next_hint 携带下一步协作建议，让接力有方向；confidence 用量化的可信度决定要不要接力。

## 面试题

1. **多 Agent 系统为什么需要通信协议？直接用函数调用不行吗？**
   答：函数调用能解决「怎么传」，解决不了「传什么、谁来接、能不能接」。A2A 规范的是信封字段、payload_type、建议的下游与置信度，上下游不必互相猜字段；同一进程内用 Pydantic 同样能实现这套契约，是否跨进程是部署选择。
2. **A2A 的「信封、路由、接力」分别对治什么问题？**
   答：信封治格式不匹配；路由治调度缺失、调度逻辑散落在各自代码里；接力治缺少运行保障——用白名单防越权、置信度熔断防低质量输出扩散。
3. **你怎样判断一个项目该不该引入 A2A？**
   答：看有没有硬依赖链路：「A 的产出必须成为 B 的输入」。没有这条链路，简单路由或单 Agent 更合适；也要看阶段，MVP 阶段先把功能闭环跑通。
'''

NOTES["02-cross-process-demo.md"] = r'''# 跨进程 A2A 演示：两个服务、一个客户端、一套信封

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
'''

NOTES["03-envelope-contract.md"] = r'''# 统一消息信封：从裸字典到强类型契约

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
'''

NOTES["04-project-audit.md"] = r'''# 盘点项目已有能力：70% 已完成，缺两个口子

## 一句话说清

引入 A2A 之前先盘账：已有的混合路由、角色名册、提示词版本管理、LangGraph 编排大约占 70%，缺的只有「统一消息信封」和「跨 Agent 接力」两块——用最小侵入补，不重构。

## 要解决的问题

1. 项目里已经具备哪些与 A2A 相关的能力？各自完成度多少？
2. 缺的是哪两块？不补会出什么问题？
3. 物理隔离和逻辑隔离怎么选？
4. 这一章的改造边界在哪（哪些不动）？

## 知识地图

```
已有（约 70%）
  ① 混合路由：关键词快筛 → 语义向量兜底        80%
  ② 角色名册 AGENT_CONFIG：8 个 Agent 已登记     90%
  ③ 提示词版本管理：缓存→DB→拼接→回写，支持回滚  80%
  ④ LangGraph 图编排：出题→中断→评分→收口       90%
缺口（本章要补）
  A. 统一消息信封：各 Agent 字段各写各的 → 上游改名，下游静默失败
  B. 跨 Agent 接力：路由单跳，跑完即结束 → 评分后无法自动接下一步
```

## 核心概念

**已有 4 项能力**

| 能力 | 实现在哪 | 为什么算 A2A 能力 |
| --- | --- | --- |
| 混合路由 | `OrchestratorService.route`：关键词快筛 → `classify_intent` 语义兜底（阈值 0.5） | 决定用户请求该进哪个 Agent/工作流，是总控的雏形 |
| 角色名册 | `AGENT_CONFIG` 8 个：flow_controller / resume_parser / quiz_generate_workflow / learning_evaluator / interview_host / interview_evaluator / difficulty_learner / note_archiver | 每个 Agent 有名字、场景、定位，是路由的基础 |
| 提示词版本管理 | `PromptTemplateManager`：缓存 → DB → 拼接 → 回写，支持回滚 | 各 Agent 的行为可追溯、可回滚，协作时才不至于漂移 |
| LangGraph 图编排 | learning：generate_quiz → wait_user_answer（interrupt）→ evaluate_answer → finalize_result | 单个 Agent 内部多节点已能串起来 |

**两块缺口**

| 缺口 | 现象 | 问题 | 补法 |
| --- | --- | --- | --- |
| 统一消息信封 | 各 Agent 字段各写各的 | 下游硬编码取字段，上游改名 → 下游静默失败 | 定义 `A2AEnvelope`（from_agent / payload_type / payload / next_agent / confidence） |
| 跨 Agent 接力 | 路由是单跳，跑完就结束 | 评分完不会自动接下一步（讲解/归档） | dispatcher 读信封的 next_agent，按白名单校验后交给下一个 Agent |

**路线取舍：物理隔离 vs 逻辑隔离**

| | 物理隔离 | 逻辑隔离（选它） |
| --- | --- | --- |
| 做法 | 独立进程 + HTTP | 同进程 + 函数调用 / Pydantic |
| 成本 | 复杂度 ×5，要起服务、处理网络 | 轻量，改几行代码 |
| 适合 | Agent 大规模集群、独立扩缩容 | 单应用内多个专家 Agent |

## 流程与对比

**改造范围（只做这些）**

- ✅ 新增 `envelope.py`、`dispatcher.py`
- ✅ `state.py` / `learning.py` / `orchestrator` 微创改造
- ❌ 不重构路由
- ❌ 不拆微服务
- ❌ 不改前端

**为什么不是全部推倒重来**：上一章已经让「学习测评」成为一条完整的 LangGraph 图（出题 → 中断 → 评分 → 收口）；缺的是跨 Agent 的标准化信封与接力规则，补上这两块就能把闭环连起来。

## 常见误区

- **一上来就重构成微服务**：微服务解决的是部署与扩缩容，不是协作格式；先把契约立起来。
- **把已有能力不当回事**：路由、名册、提示词版本、图编排本身就是 A2A 的土壤；只补缺口比例最划算。
- **把「完成度 70%」当精确指标**：那是盘点时的经验估值，不是度量。
- **不加白名单直接按 next_agent 调**：会形成越权与死循环风险。

## 自测（带答案）

1. 项目里已有的 4 项 A2A 相关能力是什么？
   答：混合路由（关键词 + 语义）、角色名册 AGENT_CONFIG、提示词版本管理、LangGraph 图编排。
2. 两个缺口分别是什么？各自会导致什么？
   答：没有统一消息信封 → 上游改字段下游静默失败；没有跨 Agent 接力 → 路由单跳，评分完就结束，接不上下一步。
3. 为什么选逻辑隔离不选物理隔离？
   答：单应用内多专家 Agent，物理隔离的复杂度 ×5（起服务、HTTP、网络），逻辑隔离用同进程函数调用 + Pydantic 就能把契约立起来。
4. 这次改造的边界是哪三条「不做」？
   答：不重构路由、不拆微服务、不改前端。

## 面试题

1. **给一个已有的多 Agent 项目做 A2A 改造，你先看什么？**
   答：先盘点：有哪些路由/名册/版本管理/图编排，缺的是契约还是调度；再定隔离级别（进程级还是同进程），最后用最小改动补齐缺口。
2. **为什么说 A2A 的核心是数据格式而不是传输方式？**
   答：不管同进程函数调用还是 HTTP，只要信封字段与语义统一，上下游就能消费；传输只影响部署与性能，不是协作的瓶颈。
3. **如何判断一个改造是「最小侵入」？**
   答：像本章：1 个新文件 + 1 个导出 + 1 个状态字段 + 评分节点 10 行；不改路由、不拆服务、不改前端。新增能力挂上去，旧调用路径照常工作。
'''

NOTES["05-handoff-dispatcher.md"] = r'''# A2A 接力调度器：三道校验，一个纯函数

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
'''

NOTES["06-learning-envelope.md"] = r'''# 在评分节点落地信封：4 处改动 + 真实代码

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
'''

NOTES["07-a2a-handoff-service.md"] = r'''# A2A 统一派发服务：让建议变成可执行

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
'''

NOTES["08-orchestrator-and-api.md"] = r'''# 从评分到接力：总控、后台任务与接口透传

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
'''

NOTES["09-summary.md"] = r'''# 总结：A2A 四层递进——定架构、立契约、控流转、保底线

## 一句话说清

从「各说各话」到「规范协作」只做四件事：定架构（逻辑隔离）、立契约（A2AEnvelope 五字段）、控流转（三道校验 + 权责分离）、保底线（静默降级 + 向下兼容）。

## 要解决的问题

1. 这一章的四层递进各是什么？
2. 「上游只能提建议，不能做决策」怎么落地？
3. 当前是自动接力吗？
4. 为什么说 A2A 是插件？

## 知识地图

```
第一层 定架构：三大问题 → 统一标准；物理隔离(三座大山) vs 单进程+内存通信 → 选逻辑隔离
第二层 立契约：裸字典靠猜 → A2AEnvelope 五字段（from_agent / payload_type / payload / next_agent / confidence）
第三层 控流转：上游只建议不能决策 → Dispatcher 三层校验（熔断 / 空值 / 白名单）
第四层 保底线：核心刚需 vs 增强体验 → 静默降级 + 全量向下兼容
```

## 核心概念

| 层 | 关键决定 | 一句话 |
| --- | --- | --- |
| 定架构 | 逻辑隔离（同进程 + 函数调用 / Pydantic） | 规范的是数据格式，不是传输方式 |
| 立契约 | 用 Pydantic 定义 `A2AEnvelope` 五个字段 | 字典靠人自律，Pydantic 靠系统强制 |
| 控流转 | `decide_next_agent`：<0.6 熔断 / 无建议终止 / 白名单 | 上游建议，调度器校验，前端执行 |
| 保底线 | 信封、调度失败都静默降级，不拖垮评分 | A2A 是插件，崩了可摘除 |

**权责划分**

```
Agent（上游）只建议 → 调度器只校验 → 前端 / 上层只执行
建议者不决策，校验者不执行，执行者不越权
```

## 流程与对比

**端到端闭环**

```
用户作答
 → evaluate_answer 评分
 → 生成信封（有薄弱点 → next_agent = note_archiver，confidence = 0.9）
 → dispatcher 三层校验通过
 → 响应 next_agent + handoff_result
 → OrchestratorService.dispatch_a2a_handoff → A2AHandoffService
 → note_archiver handler：NoteArchiveService.archive_from_state → NoteService.save_learning_quiz_note
异常 → 静默降级（skipped / blocked / pending / failed），接口照常返回评分
```

**当前是「半自动接力」**

调度器产出信号 → 前端展示「进入下一步」入口 → 用户主动点击触发。不是自动把下一个 Agent 跑完。

**四层递进的因果链**

| 因为 | 所以 |
| --- | --- |
| 不堆分布式 | 轻量架构（逻辑隔离） |
| 口头约定脆弱 | 统一契约（A2AEnvelope） |
| 不信任上游 | 三层滤网（dispatcher） |
| 要保稳定 | 降级兼容（静默降级 + 向下兼容） |

## 常见误区

- **以为 A2A 一定要上微服务**：同一进程内的 Pydantic 信封也是 A2A；隔离方式与协议是两件事。
- **以为是全自动多跳**：当前只是半自动：调度器给建议信号，前端展示按钮由用户触发。
- **把所有失败都当错误**：skipped / pending 是正常的「不接力」「还没接上」，只有 failed 才算执行失败。
- **改动了核心返回结构**：A2A 字段是可选的附加字段；核心的 score / evaluation / weaknesses / review 不变。
- **忽视日志**：后台派的真实结果只打在日志里，没有落库；排查要靠日志。

## 自测（带答案）

1. 四层递进分别是哪四层？
   答：定架构（逻辑隔离）→ 立契约（A2AEnvelope 五字段）→ 控流转（dispatcher 三层校验）→ 保底线（静默降级 + 向下兼容）。
2. 当前 A2A 是自动接力吗？
   答：不是。是半自动：调度器产出 next_agent 信号，前端展示入口，用户点击后才触发下一步。
3. 「保底线」的两道兜底是什么？
   答：全局静默降级（A2A 出错，核心评分不受影响）与全量向下兼容（新字段可选，旧客户端零风险）。
4. 为什么说「上游只能提建议，不能做决策」？
   答：next_agent 只是信封里的一项建议，必须经 dispatcher 的熔断、非空、白名单三道校验才可能被采纳，执行由路由/前端触发。

## 面试题

1. **用一句话概括 A2A 的工程本质。**
   答：它规范的是数据格式而不是传输方式；用统一信封立契约、用调度器做校验、用降级保证核心链路不被增强功能拖垮。
2. **多 Agent 协作里怎样划分「建议、校验、执行」三种职责？**
   答：上游 Agent 在信封里给 next_agent 与 confidence（建议）；dispatcher 做阈值熔断、空值终止、白名单（校验）；路由/前端只采用通过校验的 next_agent 去触发（执行）。
3. **如果让你继续演进，还会补什么？**
   答：① 真正的多跳接力（目前只接上 note_archiver，difficulty_learner 还是 pending）；② 把派发结果持久化并回传前端，而不是只打日志；③ 增加 A2A 单元测试与监控指标（拦截率、pending 率）；④ 前端入口按钮（当前前端快照还没引用 next_agent）。
'''

README = r'''# A2A 协议：让多个 Agent 说同一种外交语言

多个专家 Agent 各管一段（出题、评分、讲解、归档），单独都能跑，串起来就「割裂」。本主题从 A2A 协议的三大机制出发，用真实代码讲清：信封怎么定义、调度器怎么校验、总控怎么派发、后台任务怎么接。

## 篇目

| # | 篇 | 一句话 |
| --- | --- | --- |
| 01 | [为什么需要 A2A](01-why-a2a.md) | 协作割裂的三种表现；信封 / 路由 / 接力三大机制；何时不需要 |
| 02 | [跨进程 A2A 演示](02-cross-process-demo.md) | 8001 出题 + 8002 评分 + 控制台客户端的主循环 |
| 03 | [统一消息信封](03-envelope-contract.md) | 从 9 字段 TypedDict 信封到 5 字段 Pydantic 契约 |
| 04 | [盘点项目已有能力](04-project-audit.md) | 已有 70%、两个缺口、逻辑隔离路线与改造边界 |
| 05 | [A2A 接力调度器](05-handoff-dispatcher.md) | decide_next_agent：阈值熔断、空值终止、白名单 |
| 06 | [在评分节点落地信封](06-learning-envelope.md) | 四处改动；有薄弱点 → note_archiver；无 → 0.4 熔断 |
| 07 | [A2A 统一派发服务](07-a2a-handoff-service.md) | 五种状态；注册表 + handler；_handle_note_archiver |
| 08 | [总控、后台任务与接口透传](08-orchestrator-and-api.md) | dispatch_a2a_handoff；BackgroundTasks；next_agent / handoff_result |
| 09 | [总结](09-summary.md) | 四层递进：定架构 → 立契约 → 控流转 → 保底线 |

## 读法

- 01 → 02 → 03：先懂为什么，再看一版跨进程演示，最后立契约。
- 04：盘点已有能力，知道这一章为何只补两个缺口。
- 05 → 06 → 07 → 08：调度器 → 信封生成 → 统一派发 → 总控与 HTTP 接口，一条完整的调用链。
- 09：收束。

## 主线

```
评分节点生成 A2AEnvelope → state.a2a_envelope 持久化
  → decide_next_agent（三道校验）
  → OrchestratorService.dispatch_a2a_handoff
  → A2AHandoffService.dispatch → 注册的 handler（note_archiver）→ 学习笔记归档
```
'''


def main():
    for name, text in NOTES.items():
        (D / name).write_text(text.rstrip("\n") + "\n", encoding="utf-8")
    (D / "README.md").write_text(README.rstrip("\n") + "\n", encoding="utf-8")
    print("wrote", len(NOTES) + 1, "files to", D)


if __name__ == "__main__":
    main()
