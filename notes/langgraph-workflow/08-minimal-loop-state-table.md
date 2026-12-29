# 状态表与 State 演变：跨请求的「记忆」存在哪

## 一句话说清

HTTP 挂不住「等用户作答」，所以状态不能放程序变量，必须落一张 `workflow_runs` 表：`/start` 结束时把 State 序列化进 `state_json` 并返回 `run_id`，`/submit/{run_id}` 时按 `run_id` 取回、合并答案、续跑、把终态写回 `completed`——LangGraph 串联步骤，数据库连接请求，`run_id` 定位状态。

## 要解决的问题

1. 为什么状态不能放程序变量、也不能只放内存？跨请求时差在哪？
2. `workflow_runs` 表存哪些字段？`state_json` 里装的是什么？
3. 从「启动前」到「完成后」，State 依次变成什么样？
4. 提交子图有哪几个节点，各产出什么？
5. 「断点续传」和「同一份试卷不能被重复批改」在数据层怎么体现？

## 知识地图

```
启动前（created）
  → POST /start → prepare_learning_context（规范化/准备上下文）
                 → generate_quiz（LLM 出题）
  → 序列化 state → workflow_runs.state_json（status=waiting_answer）→ 返回 run_id + quiz

【用户作答，时长不定；这中间没有任何连接保持】

  → POST /submit/{run_id} → 按 run_id 读 state_json → 合并 answers（grading）
  → 提交子图：evaluate_quiz → generate_review → prepare_note_archive
  → status=completed → 写回 state_json → 返回 score / evaluation / weaknesses / review
```

## 核心概念

| 概念 | 说明 |
| --- | --- |
| 「两次请求，一套记忆」 | 启动（Start）只出题存状态；提交（Submit）带 `run_id` 和答案回来，恢复状态再评分点评；中间是时长不定的用户作答 |
| 状态表 `workflow_runs` | 连接前后端请求的桥梁：存是「序列化 `state_json`」，取是「按 `run_id` 反序列化」 |
| 题目的四个归属 | `POST /start` = 老师发卷子；`quiz` = 试卷；`run_id` = 试卷编号；`POST /submit` = 学生交卷；`evaluate_quiz` = 批改；`generate_review` = 写评语 |
| 断点续传 | 用户凭 `run_id` 可以恢复答题状态，体验无缝衔接 |
| `state_json` | 整个 State 的 JSON 快照；表另有 `status` 列冗余存当前阶段便于查询 |

**`workflow_runs` 表的字段（第 15 章给出的要求）**

| 字段 | 用途 |
| --- | --- |
| `run_id` | 工作流唯一标识（主键/查询键），也用作 checkpointer 的 `thread_id` |
| `user_id` | 归属用户；查询时必须 `WHERE user_id = 当前用户`，防越权读他人状态 |
| `session_id` | 所属会话（对话流） |
| `workflow_type` | 哪种工作流（如 `learning`），提交时校验类型 |
| `status` | 当前阶段：`created` → `waiting_answer` → `grading` → `completed`，出错 `failed` |
| `state_json` | 完整 State 的序列化存储（题目、答案、评分明细、薄弱点、评语…） |
| `error_message` | 失败时的错误信息 |
| `created_at` / `updated_at` / `completed_at` | 创建 / 更新 / 完成时间 |

## 流程与对比

### 1. 两个子图各管一段

| 子图 | 节点 | 职责 |
| --- | --- | --- |
| 启动图（2 个节点，顺序） | `prepare_learning_context` | 规范化题目数量、准备上下文、更新状态 |
| | `generate_quiz` | 调 LLM 生成题目，把状态更新为 `waiting_answer` |
| 提交图（3 个节点） | `evaluate_quiz` | 调 LLM 逐题评分并给简评 |
| | `generate_review` | 调 LLM 总结薄弱点与总评 |
| | `prepare_note_archive` | 整理数据、生成笔记草稿/准备交接 |

> 本章的「提交图」是课堂讲解用的三节点画法；仓库真实实现把评分与点评合并成一个 `evaluate_and_review` 节点（再看下一篇代码走读）。

### 2. State 演变全过程（1/2）：启动

```jsonc
// 启动前 · 服务组装初始状态
{
  "user_id": 1, "session_id": 10,
  "request_text": "出 5 道 Python 闭包题",
  "question_count": 5,
  "status": "created",
  "provider": "deepseek"
}

// 启动后 · 新增 quiz 字段，状态变为 waiting_answer
{
  "user_id": 1, "session_id": 10,
  "request_text": "出 5 道 Python 闭包题",
  "quiz": { "title": "闭包练习", "questions": [...] },
  "question_count": 5,
  "status": "waiting_answer"
}
```

机制：服务组装初始状态 → 启动图跑完 → 新增 `quiz` 字段、`status` 变 `waiting_answer` → 序列化存入数据库。

### 3. State 演变全过程（2/2）：提交与完成

```jsonc
// 提交时 · 状态合并：从数据库取出状态，并合并用户答案
{
  "run_id": "lab-240520-102",
  "quiz": { ... },
  "answers": [ { "q1": "B" }, { "q2": "闭包可记住外部变量" } ],
  "status": "waiting_answer"   // 进图前置为 grading
}

// 完成后 · 结果归档：评分、点评、笔记草稿等终态结果，状态 completed
{
  "score": 85,
  "status": "completed",
  "evaluation": { "q1": "正确", "q2": "回答不完整" },
  "weaknesses": ["闭包变量捕获", "作用域链"],
  "review": "需强化闭包保存外部变量的理解"
}
```

### 4. 端到端时序（15.6 的流程）

```
前端 POST /start
  → 校验 session_model = 0 → 组装初始 state
  → 启动学习图 → prepare_learning_context（准备上下文）
  → generate_quiz（LLM 出题）
  → 保存 workflow_runs.state_json → 返回 run_id + quiz

【用户作答】前端渲染表单 → 用户提交答案 → POST /submit

  → 读取历史状态 → 合并 answers
  → 提交答案图 → evaluate_and_review（LLM 评分点评）
  → 生成评分结果（分数 / 评估 / 薄弱点）
  → 更新状态（completed）
  → 返回评分结果（score + evaluation + weak_points）
```

### 5. 为什么是「两张图 + 状态表」，而不是一张图跑到底

| 维度 | 两张图 + `workflow_runs`（本章） | 单图 + 原生 `interrupt()`（下一章） |
| --- | --- | --- |
| LangGraph 暂停状态 | 停在内存里，进程/请求结束就没了 | checkpointer 持久化，按 `thread_id` 可恢复 |
| 等待用户 | 拆成两次独立请求，中间不保持连接 | 图在 `interrupt()` 处真正暂停 |
| 恢复方式 | 服务层读 `state_json` 手工拼 State 再进提交图 | 从断点节点继续（节点重跑，`interrupt()` 直接返回 resume 值） |
| 适用 | 最小可行、最容易理解的闭环 | 需要人工补全、审批、多轮停留的生产流程 |

### 6. 关键收获（课堂原话五条）

1. **流程拆解**：为应对「暂停」特性，把流程拆成两次请求。
2. **图即步骤**：LangGraph 的节点是函数，边是顺序。
3. **数据库是桥梁**：`workflow_runs` 表 + `run_id` 共享状态，支持断点续传。
4. **类比驱动**：用「考试」类比快速理解和规划。
5. **渐进式开发**：先跑通最小闭环，再逐步增加复杂度。

## 常见误区

- **把 state 放进程变量 / 类属性**：请求结束就丢，多实例还不共享；必须外部存储。
- **只存 quiz 不存 status**：提交时不知道当前在哪个阶段；应该校验 `status == waiting_answer` 才允许提交，防止一份试卷被重复批改。
- **提交时重新出题**：错。必须按 `run_id` 读回原题与答案，否则评分对象都变了。
- **按 run_id 查但不带 user_id**：会让人拿到别人的试卷／成绩；查询要同时按 `user_id` 过滤。
- **忘记 `state_json` 需要能 JSON 序列化**：State 里要放纯数据（dict/list/str），别塞对象或 db session。
- **把「断点续传」等同于「服务不挂」**：断点续传靠的是库里的快照，不是保持连接。
- **以为这已经是终态方案**：下一章会用 `interrupt()` + checkpointer 把两张图合并成一张。

## 自测（带答案）

1. 为什么必须有一张状态表？放程序变量不行吗？
   答：两次 HTTP 请求之间隔着时长不定的用户作答；程序变量在请求结束即丢、跨服务器内存也无法共享。所以启动结束时把状态序列化进 `workflow_runs.state_json`，提交时按 `run_id` 取回反序列化。
2. State 从启动前到完成经历哪几个阶段？每个阶段新增/变了什么？
   答：`created`（初始：user_id、session_id、request_text、question_count、provider）→ `/start` 后 `waiting_answer`（新增 quiz）→ 提交时合并 answers、进入 `grading` → 完成后 `completed`（新增 score、evaluation、weaknesses、review 等），异常为 `failed`。
3. 提交子图有哪三个节点，各做什么？
   答：`evaluate_quiz` 逐题评分并给简评；`generate_review` 总结薄弱点与总评；`prepare_note_archive` 整理数据、生成笔记草稿以备归档。
4. 「考试类比」各部件对应什么？
   答：`start`=老师发卷子；`quiz`=试卷；`run_id`=试卷编号；`submit`=学生交卷；`evaluate_quiz`=老师批改打分；`generate_review`=老师写评语。
5. 「断点续传」在数据层靠什么实现？
   答：靠 `workflow_runs.state_json` + `run_id`：用户凭 `run_id` 可以随时取回状态继续作答或查看结果。

## 面试题

1. **你说用 LangGraph 做工作流，可 HTTP 无状态，中间要等用户作答几小时，你怎么让流程「停」下来？**
   答：本章的最小方案是把流程拆成两张子图（启动图 prepare_learning_context→generate_quiz；提交图 evaluate_quiz→generate_review→prepare_note_archive），中间用 `workflow_runs.state_json` 按 `run_id` 保存与恢复状态，两次请求分别对应发卷和交卷；进阶方案是单图 + `interrupt()` + checkpointer（下一章）。
2. **`run_id` 与 `thread_id`、`user_id` 分别是什么关系？**
   答：`run_id` 是一次测评/工作流运行的唯一标识，写在 `workflow_runs` 里也作为 checkpointer 的 `thread_id`；`user_id` 用于归属校验，所有查询都要 `WHERE user_id=当前用户`，不能凭 run_id 就相信请求者。
3. **状态表怎么防重复提交、防越权？**
   答：提交前校验 `run.workflow_type` 与 `run.status == "waiting_answer"`（否则 400「当前工作流不可提交答案」），完成即改 `completed`；查询按 `run_id + user_id` 联合定位，找不到统一 404「工作流记录不存在」，不泄露他人 id 是否存在。
