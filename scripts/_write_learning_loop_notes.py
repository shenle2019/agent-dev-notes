# -*- coding: utf-8 -*-
"""生成 notes/learning-loop/ 主题笔记：学习模式全链路（笔记归档 / 自动重试 / 总控派发）。"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "notes" / "learning-loop"

FILES = {}

FILES["01-why-learning-loop.md"] = r'''# 01 为什么学习模式要全链路闭环

> **一句话说清**：学习模式的终点不是「答完题看个分」，而是把这次测评沉淀成可保存、可追溯、可复习的笔记——把「测完就结束」改造成学习闭环。

## 要解决的问题

- **测评结束即失联**：分数、薄弱点、总评都在 `workflow_runs.state_json` 里，一关页面就只剩聊天流水；下一次复习要重新翻。
- **接力停在「建议」**：A2A 交接单写明了 `next_agent=note_archiver`，但那只是一个字段——没人真的去调用笔记智能体。
- **笔记能力是空壳**：`AGENT_CONFIG` 里已有 `note_archiver` 的名字，但背后没有服务、没有表、没有写回。
- **分散调用会成网**：如果评分节点直接调笔记服务、笔记服务再调别的服务，服务之间互相调用，依赖会越来越乱。

## 知识地图

```
已有：总控（调度入口）· 测评服务 · 状态表（运行状态）· A2A 交接单（来源/内容/建议/可信度）
缺口：交接单停在「建议」→ 要升级为「派发」；笔记能力只是名字 → 要落地成真实服务
本章只跑一条链路：测评智能体（learning_evaluator）→ 笔记智能体（note_archiver）
```

- 上游：第 11 章的学习工作流（出题 → 中断等答案 → 评分）与第 12 章的 A2A 信封、调度器、统一派发服务。
- 下游：笔记表 `notes`、笔记归档服务、笔记幂等保存，以及之后可扩展的「按薄弱点出复习计划」。
- 目标链路：**出题 → 答题 → 评分 → 笔记整理 → 落库保存**；本质转变是从「全自动」走向「局部自动化」。

## 核心概念

| 概念 | 一句话 | 落在哪 |
| --- | --- | --- |
| 运行状态 state | 一次测评的完整数据（题、答、分、弱点、评语、信封） | `workflow_runs.state_json` |
| A2A 交接单 | 专家产出的「下一步建议」，含来源、内容、建议对象、可信度 | `state["a2a_envelope"]` |
| 派发 | 总控校验交接单后，真的把活交给下一个智能体 | `OrchestratorService.dispatch_a2a_handoff` |
| 笔记归档 | 把测评 state 整理成结构化 Markdown 笔记 | `NoteArchiveService` |
| 独立笔记表 | 笔记是长期学习资产，不是聊天记录的一部分 | `notes` 表（`Note` 模型） |
| 幂等 | 同一测评重复点击「生成笔记」不会生成两条记录 | `uk_note_source (user_id, source_run_id)` |

## 流程与对比

**核心设计原则（四条）**

1. **专家只做自己的事**：产出标准交接单，由总控统一校验派发。
2. **本章只跑一条链路**：测评智能体 → 笔记智能体，先打通再谈扩展。
3. **触发方式两条腿**：自动触发 + 用户点击「生成笔记」的手动触发。
4. **禁止服务之间直接互调**：避免形成网状依赖。

**类比**：运动员只管交接棒；裁判和赛道组织者决定「能不能接、怎么接」。

**旧 vs 新**

| 维度 | 改造前 | 改造后 |
| --- | --- | --- |
| 评分后的动作 | 返回分数，流程结束 | 生成 A2A 信封 → 总控派发 → 笔记智能体 |
| 笔记智能体 | `AGENT_CONFIG` 里的一个名字 | `NoteArchiveService` 真实服务 |
| 学习成果 | 聊天流水、运行状态 | 独立的 `notes` 行，带标签与来源 run_id |
| 触发 | 无 | 提交答案后自动（后台）派发 |
| 失败时 | 抛异常，信息散落 | 统一 failed 状态 + 失败节点 + 错误信息 |

## 常见误区

- **把「加一个笔记功能」当目标**。闭环的目标是「可沉淀、可追溯、可复习」，不是多一个接口。
- **让笔记智能体去读聊天记录**。输入应该是 `workflow_runs.state_json`——结构化、稳定、可追溯。
- **让评分节点直接调用笔记服务**。那叫直连，不叫接力；下游只能由派发层调用。
- **只写自动触发**。还要留手动入口，用户想「把这次测评整理成笔记」时点一下就能生成。
- **只生成不落库**。没有表、没有幂等、没有状态回写，等于没做。

## 自测（带答案）

1. **目标链路五步是什么？**
   答：出题 → 答题 → 评分 → 笔记整理 → 落库保存。
2. **「从全自动到局部自动化」具体指什么？**
   答：出题、评分仍由大模型自动完成；「是否生成笔记」这一步允许用户手工触发，同时保留自动派发。
3. **当前已有基础哪四块？**
   答：总控（调度入口）、测评服务、状态表（记录运行状态）、A2A 交接单（含来源、内容、下一步建议、可信度）。
4. **两个缺口是什么？**
   答：交接单停在「建议」需升级为「派发」；笔记能力只是名字需落地为真实服务。
5. **为什么不能各服务互相直接调用？**
   答：会形成网状依赖；新加一个智能体要改很多调用方，也难以统一校验、统一排查。

## 面试题

**Q：如果让你设计「学习测评 → 自动生成笔记」，最关键的架构决定是什么？**

A：把「专家做业务」和「总控做调度」分开。评分节点只产出 `A2AEnvelope`（带 `next_agent`、`confidence`），不直接调用笔记服务；统一派发层负责校验和转发；笔记服务只负责把 state 变成结构化笔记并幂等保存。这样以后加「错题讲解」「复习计划」等下游，只需要注册 handler。

**Q：为什么不让笔记智能体直接读聊天消息表？**

A：聊天消息是对话流水、结构松、噪声大；`state_json` 是这一次测评的结果契约（题目、答案、评分、薄弱点、评语都在），可追溯（`run_id`）。以 state 为输入，笔记的生成才稳定、可复现。

**Q：交接单（信封）和派发有什么区别？**

A：信封只表达「我建议下一步交给谁、为什么、数据是什么」；派发是总控拿到信封后做安全校验并真的调用下游。信封是意图，派发是执行。

**Q：为什么笔记要单独建表，而不是塞在聊天消息的 `response_payload` 里？**

A：生命周期不同。聊天是对话流水，笔记是长期学习资产；独立表才能按用户查、按类型分、被引用、被编辑删除，也能用 `source_run_id` 做幂等约束。
'''

FILES["02-note-agent.md"] = r'''# 02 笔记智能体做什么

> **一句话说清**：笔记智能体 = 吃进去一次测评的 state，吐出来一份带标题、Markdown 正文、标签和扩展信息的结构化笔记。

## 要解决的问题

- 大模型看不懂「原始 state」：题目、答案、分数、薄弱点、评语散在几十个字段里，要整理成人能读的 Markdown。
- 前端需要的不只是一段文本：还要标题、标签、扩展信息（分数、来源 `run_id`、题量）才能展示和检索。
- 模型输出不可靠：可能回 JSON、包代码块、漏字段、带空占位符——需要服务端做清洗和补齐。

## 知识地图

```
输入：来自运行状态 state  →  题目 / 答案 / 评分 / 薄弱点 / 建议
输出结构：标题 / 正文（Markdown）/ 标签 / 扩展信息
正文固定四段：测评概览 → 薄弱点总结 → 错题复盘 → 复习建议
要求：只输出结构化数据，内容适合前端直接渲染
```

## 核心概念

| 字段 | 类型 | 来源 | 说明 |
| --- | --- | --- | --- |
| `title` | str | 模型正文里的第一个 `#` 标题，或首行 | 取不到就用「学习测评复盘」 |
| `content` | str | 模型输出的 Markdown 正文 | 必须含四个 `##` 小标题 |
| `tags` | list[str] | `state["weaknesses"][:3]` | 没有薄弱点就给 `["学习测评"]` |
| `metadata` | dict | 服务层补的 | `score` / `source_run_id` / `source_agent` / `weaknesses` / `question_count` / `content_format` |

**正文四个必须出现的小标题**（`REQUIRED_CONTENT_HEADINGS`）：

- `## 测评概览`
- `## 薄弱点总结`
- `## 错题复盘`
- `## 复习建议`

## 流程与对比

**提示词里写死的五条硬要求**（内置默认模板）

1. 正文必须完整包含上面四个小标题；
2. 只围绕本次测评结果、薄弱点和错题复盘，**不要**输出目标岗位、学习者画像或背景信息；
3. 不要编造不存在的题目、选项或答案；
4. 不要输出「好的」「已收到」等对话式开场白，直接从 Markdown 标题开始；
5. 只能输出 Markdown 正文。

**谁负责什么**

```
模型：只写 Markdown 正文（不含 JSON 包装）
服务层：从正文里抽 title、把 weaknesses 变成 tags、用 state 补 metadata
数据库：保存 title/content/tags/metadata，并记录 source_run_id
```

这也解释了一个表面矛盾：**「输出结构」有四个字段，但提示词只让模型输出 Markdown 正文**——因为其余三个字段由服务层 `_archive_from_model_text` 补齐，不指望模型稳定生成结构化 JSON。

## 常见误区

- **把整段 state 原样丢给模型，不做格式约束**。模型会给闲聊式开场，也可能漏章节。
- **让模型输出 JSON（含 title/tags/metadata）**。JSON 里的 Markdown 正文会被转义、换行损坏；让模型只写正文，元数据服务层补，更稳。
- **忘记「不要编造题目」这条**。笔记一旦编造错题，就是负价值。
- **把空字符串当有效输出**。`_invoke_note_markdown` 会判 `if not text.strip(): raise ValueError`。

## 自测（带答案）

1. **笔记智能体的输入是什么？**
   答：来自运行状态（`workflow_runs.state_json`）的题目、答案、评分、薄弱点、建议。
2. **输出哪四个字段？**
   答：标题、正文（Markdown 格式）、标签、扩展信息（`title` / `content` / `tags` / `metadata`）。
3. **正文必须包含哪四段？**
   答：测评概览、薄弱点总结、错题复盘、复习建议（`##` 二级标题）。
4. **tags 是怎么来的？**
   答：取 `state["weaknesses"]` 前三个；为空时给 `["学习测评"]`。
5. **默认提示词的「五条硬要求」中，哪条最容易漏？**
   答：不要让模型写学习者画像/目标岗位——只围绕本次测评；以及不要编造题目。

## 面试题

**Q：为什么提示词只让模型输出 Markdown 正文，而不是整个 JSON？**

A：生成质量与稳定性。让模型写一大段 Markdown 再塞进 JSON 字符串容易转义损坏、甚至中途截断；仅输出正文，标题能按首个 `#` 标题抽，标签、分数、来源从 state 派生。元数据本就由服务端掌控，不该交给模型猜。

**Q：怎么保证模型一定写出四个章节？**

A：两层：提示词里明确要求；生成后再做一次「空/占位符清理」。实际代码 `REQUIRED_CONTENT_HEADINGS` 是常量，但最终 `_archive_from_model_text` 没有拒绝缺章节的输出——这是可补强的点（可加校验并在失败时回退模板/重试）。

**Q：笔记标题怎么取？取不到怎么办？**

A：逐行扫描，取第一个以 `#` 开头的行，去掉 `#` 取前 80 字符；没有标题行就取第一行非空文本前 80 字符；都没有就用「学习测评复盘」。
'''

FILES["03-note-table.md"] = r'''# 03 为什么需要独立笔记表

> **一句话说清**：聊天记录是对话流水，笔记是长期学习资产——它需要自己的表、唯一的幂等键和回写状态。

## 要解决的问题

- 把笔记塞在 `chat_messages.response_payload` 里：消息一删、分页一裁，笔记就没了。
- 用户重复点「生成笔记」→ 重复调模型 → 反复落库 → 一堆重复笔记。
- 笔记生成完了，运行状态里却不知道（`note_id` 没有、`note_status` 没有）——前端没法显示「已生成」。

## 知识地图

```
notes 表（Note 模型）
  ├─ 唯一约束 uk_note_source (user_id, source_run_id)  → 幂等
  ├─ 索引 idx_user_note_type (user_id, note_type)       → 按用户/类型查
  └─ 字段：id / user_id / session_id / source_run_id / note_type / title / content
           / tags / metadata_json / created_at / updated_at
保存成功 → 回写 workflow_runs.state_json：note_id / note_status = "completed"
```

## 核心概念

| 字段 | 类型 | 含义 |
| --- | --- | --- |
| `id` | 自增主键 | 笔记编号 |
| `user_id` | FK `users.id` | 用户编号（数据隔离） |
| `session_id` | 可空 | 来源会话 |
| `source_run_id` | String(64)，索引 | 来源工作流运行 ID —— 幂等键之一 |
| `note_type` | String(64) | 笔记类型（如学习测评笔记） |
| `title` | String(255) | 笔记标题 |
| `content` | MEDIUMTEXT | Markdown 正文 |
| `tags` | JSON 字符串数组 | 知识点标签 |
| `metadata_json` | JSON（列名 `metadata`） | 分数、来源、题量等扩展信息 |
| `created_at` / `updated_at` | Unix 秒 | 创建 / 更新时间 |

**幂等保证**：`UniqueConstraint("user_id", "source_run_id", name="uk_note_source")` —— 一个用户的同一次测评，最多一条笔记。应用层还会先按 `user_id + source_run_id` 查一次，已有就直接返回旧记录。

## 流程与对比

**为什么不能用聊天消息表当笔记表**

| 维度 | 聊天消息 `chat_messages` | 笔记 `notes` |
| --- | --- | --- |
| 用途 | 对话流水（每轮都有） | 学习资产（一次测评一条） |
| 生命周期 | 跟会话，可滚动删除 | 长期保存，可被引用、编辑、删除 |
| 检索 | 按会话分页 | 按用户、按 `note_type`、按标签 |
| 幂等 | 无 | `(user_id, source_run_id)` 唯一 |
| 内容 | `response_text` 拼出来的一段话 | 结构化四段 Markdown |

**状态回写（只回写两个小字段）**

- `state["note_id"] = note.id`
- `state["note_status"] = "completed"`

不把完整笔记正文塞回 `state_json`：状态表只放「指针」，正文在 `notes.content` 里——避免状态膨胀、也避免两处正文不一致。

## 常见误区

- **用标题当唯一键**。标题会重复（「学习测评复盘」），不能当幂等依据；必须是 `(user_id, source_run_id)`。
- **只靠应用层查重，不建唯一约束**。并发两次点「生成笔记」，应用层查重会被穿透；数据库唯一约束是最后防线。
- **把完整笔记内容写回 state_json**。状态表会膨胀，且正文有了两个副本——只回写 `note_id` 与 `note_status`。
- **生成笔记后忘了回写状态**。用户看不到「已生成」，前端按钮一直亮着，误以为失败又点一次。

## 自测（带答案）

1. **笔记表的唯一约束是什么？**
   答：`uk_note_source (user_id, source_run_id)`——同一用户同一次运行只能有一条笔记。
2. **notes 表比 chat_messages 多了什么？**
   答：`title`、Markdown `content`、`tags` JSON 数组、`metadata_json`、`source_run_id`、`note_type`、唯一约束与用户/类型索引。
3. **保存成功后回写哪两个字段？**
   答：`note_id` 和 `note_status="completed"`。
4. **为什么只回写两个字段，不回写正文？**
   答：避免状态表膨胀和正文两处不一致；state 里只保存指针即可。

## 面试题

**Q：幂等要怎么做才可靠？**

A：两层：应用层先按 `(user_id, source_run_id)` 查询，有就返回；数据库层加唯一约束兜底。再进一步可加锁或用 `INSERT ... ON CONFLICT DO NOTHING`，在高并发下也不产生重复。

**Q：为什么笔记要有 `source_run_id`？**

A：可追溯——知道这条笔记来自哪一次测评；也是幂等键（重试不会重复生成）；以后要按测评结果回溯复盘也靠它。

**Q：笔记和运行状态的关系怎么描述？**

A：运行状态是过程数据（每步状态、答案、评分），笔记是沉淀数据（成品）。关系是一对一（`source_run_id` 唯一），state 里只存指针 `note_id`。
'''

FILES["04-full-chain.md"] = r'''# 04 完整执行链路：从评分到笔记落库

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
'''

FILES["05-note-archive-service.md"] = r'''# 05 NoteArchiveService：把 state 变成结构化笔记

> **一句话说清**：`NoteArchiveService` 负责「调模型 + 清洗 + 补字段」三件事：优先用数据库里的提示词模板，拿不到就退回内置模板，模型只写 Markdown，标题/标签/metadata 由代码补。

## 要解决的问题

- 输入是一大坨 `state`（题目、答案、评分、薄弱点、评语），要变成一篇人可读、前端可直接渲染的笔记。
- 提示词要能版本化管理（存在 `prompt_templates` 表），又要能在模板缺失时兜底，不能一没配就崩。
- 模型可能返回空、返回列表、返回带占位符的文本——都要清洗。

## 知识地图

```
NoteArchiveService(db, llm=None, provider="deepseek")
  ├─ archive_from_run(user_id, run_id)    # 从 workflow_runs.state_json 读
  │     └─ get_run_or_404 → state 补 run_id/status → archive_from_state
  └─ archive_from_state(user_id, state)   # 已被 A2A 派发直接调用
        ├─ 403 越权校验
        ├─ _build_prompt(state)         # 模板 + 注入变量 + state_json
        ├─ _invoke_note_markdown(prompt, state)  # 调模型 → 清洗
        └─ _archive_from_model_text(text, state) # → {title, content, tags, metadata}
```

## 核心概念

| 方法 | 行号 | 干什么 |
| --- | --- | --- |
| `archive_from_run(user_id, run_id)` | 37 | 用 `WorkflowRunService.get_run_or_404` 取 run → `dict(run.state_json)` → 补 `run_id`/`status` → 调 `archive_from_state` |
| `archive_from_state(user_id, state)` | 45 | 校验 `state["user_id"]` 与 `user_id` 一致（不一致 403）；`_build_prompt` → `_invoke_note_markdown`；异常 print 并 `raise_error(500, f"笔记生成失败: {exc}")` |
| `_build_prompt(state)` | 57 | `json.dumps(state, ensure_ascii=False, indent=2)`；读 `AGENT_CONFIG["note_archiver"]["scene"]`（= `"note"`）；`prompt_template_manager.get_full_prompt("note_archiver", scene, db)`；空则 `_default_prompt_template()`；模板缺 `{state_json}` 就自动追加；替换变量 |
| `_inject_template_vars(template, state)` | 82 | 填 `{request_text}`、`{question_count}`、`{weak_topics}`（weaknesses 用「、」拼）；其他占位符全部清空，`{state_json}` 保留 |
| `_invoke_note_markdown(prompt, state)` | 69 | `model = self.llm or get_chat_model(provider)`；`model.invoke(prompt)`；content 为 list 时拼接；`not text.strip()` → `ValueError("模型没有返回笔记内容")`；`_archive_from_model_text` |
| `_archive_from_model_text(text, state)` | 97 | `PLACEHOLDER_PATTERN.sub("", text.strip())` 清残留占位符；抽 title；算 weaknesses；组装 metadata 返回 |
| `_extract_title_from_text(content)` | 115 | 找第一个 `#` 开头行，去 `#` 取前 80 字；否则取首个非空行前 80；否则「学习测评复盘」 |
| `_default_prompt_template()` | 129 | 内置兜底模板：只输出 Markdown 正文 + 五条硬要求 |

## 流程与对比

**`_archive_from_model_text` 组装出的四个字段**

```python
content = PLACEHOLDER_PATTERN.sub("", text.strip())
title = self._extract_title_from_text(content)
metadata = {
    "score": int(state.get("score") or 0),
    "source_run_id": str(state.get("run_id") or ""),
    "source_agent": "learning_evaluator",
    "weaknesses": weaknesses,
    "question_count": int(quiz.get("question_count") or len(questions)),
    "content_format": "markdown",
}
return {"title": title, "content": content,
        "tags": (weaknesses or ["学习测评"])[:3], "metadata": metadata}
```

**模板优先级**

```
prompt_template_manager.get_full_prompt(agent, scene, db)   # 数据库模板（支持版本/缓存）
        ↓ 没有
_default_prompt_template()                                  # 服务内置兜底
```

**占位符策略**

- 核心占位符 `{state_json}` 一定会被替换成整个 state 的 JSON——如果模板漏写，代码会 `print` 警告并自动在末尾追加「输入 state JSON：\n{state_json}」。
- 其它占位符（`{request_text}` 等）白名单替换；不认识的占位符用 `PLACEHOLDER_PATTERN = r"\{[a-zA-Z_][a-zA-Z0-9_]*\}"` 找出来全部清空，避免把 `{看不懂}` 留在正文里。
- 模型输出后还要再 `PLACEHOLDER_PATTERN.sub("", ...)` 清一遍（防模型把占位符抄回来）。

## 常见误区

- **用 f-string 拼 state JSON**：state 里有 `{` `}` 会把格式串打坏；代码用 `json.dumps` + `.replace("{state_json}", state_json)`。
- **忘了越权校验**：`archive_from_state` 里 `if state.get("user_id") is not None and int(state["user_id"]) != user_id: raise_error(403)`。
- **空模型输出不处理**：会写出空笔记；`if not text.strip(): raise ValueError("模型没有返回笔记内容")`。
- **默认模板缺失「不要编造」等约束**：五条硬要求都要保留。
- **目录里重复的 NoteService**：`note_service.py` 里还有一个 `NoteManagementService` 负责笔记 CRUD，而 `NoteService`（保存 + 回写）在 `note_archive_service.py` 里——名字相近，别找错文件。

## 自测（带答案）

1. **`archive_from_state` 的越权校验怎么写的？**
   答：如果 `state.get("user_id")` 不为 None 且转 int 后不等于传入 `user_id`，`raise_error(403, "无权归档其他用户的学习测评结果")`。
2. **提示词模板哪里来？缺失怎么办？**
   答：`prompt_template_manager.get_full_prompt("note_archiver", scene, db)`；空就 `_default_prompt_template()`。
3. **模型返回了带 `{foo}` 的文字怎么办？**
   答：`_archive_from_model_text` 用 `PLACEHOLDER_PATTERN.sub("", ...)` 清掉。
4. **`metadata` 里六个键？**
   答：`score`、`source_run_id`、`source_agent`（= `"learning_evaluator"`）、`weaknesses`、`question_count`、`content_format`（= `"markdown"`）。
5. **`archive_from_run` 和 `archive_from_state` 有什么区别？**
   答：前者按 `run_id` 从库里取 run 的 `state_json`；后者直接吃传入的 state（A2A 派发时用，省一次查库，但会补做 403 校验）。

## 面试题

**Q：把提示词模板放数据库，和写死在代码里比有什么好处？**

A：可以按版本管理、随时回滚，不同场景/用户可用不同模板；不用发版。代价是要处理缓存一致性、模板缺占位符的容错——所以要有内置兜底模板 + 缺 `{state_json}` 自动追加 + 未知占位符清空。

**Q：为什么 `archive_from_state` 要做 `user_id` 校验？**

A：A2A 上下文里 `user_id` 是调用方（路由层）给的，state 里的 `user_id` 是数据本身。不校验就可能把别人的测评结果归档到自己的笔记里；这项校验放在服务入口，任何调用方都绕不过。

**Q：如果模型输出格式飘了（没标题、多了前置语）怎么办？**

A：标题提取是宽松的：按 `#` 行找，找不到用首个非空行，再不行用默认；`PLACEHOLDER_PATTERN` 清洗。若要更严格，应加上「四个小标题必须出现」的校验，不满足则重试或降级到模板生成。
'''

FILES["06-note-service-idempotent.md"] = r'''# 06 NoteService：幂等保存与状态回写

> **一句话说清**：`NoteService.save_learning_quiz_note` 负责「先查后插」原子地保存一条笔记，并把 `note_id` / `note_status` 写回工作流 state——同一测评重复触发只出一条。

## 要解决的问题

- 同一 `run_id` 被重复派发（重试、用户重复点），不能生成两条笔记。
- 保存完要更新运行状态，让前端知道笔记已生成；但只写指针，不把正文抄回 state。
- 笔记要能按用户隔离、能列出、能编辑删除。

## 知识地图

```
NoteService(db).save_learning_quiz_note(user_id, session_id, source_run_id, archive, note_type=None)
  ① query Note where user_id=… and source_run_id=…
  ② 没有 → new Note(...) → add → commit → refresh
     有   → print("笔记已存在") 直接复用
  ③ _mark_workflow_note_completed(user_id, source_run_id, note.id)
       → state["note_id"] = note.id
       → state["note_status"] = "completed"
       → WorkflowRunService.update_run(...)
  ④ return _to_dict(note)
```

## 核心概念

| 方法 | 行号 | 说明 |
| --- | --- | --- |
| `save_learning_quiz_note(*, user_id, session_id, source_run_id, archive, note_type=None)` | 153 | 幂等保存：查 `Note.user_id` + `Note.source_run_id`；新建时写 `title=archive["title"] or "学习测评复盘"`、`content=archive["content"]`、`tags=ensure_list(archive.get("tags"))`、`metadata_json=archive["metadata"]` |
| `_mark_workflow_note_completed(user_id, run_id, note_id)` | 193 | 读 `run.state_json` → 写 `note_id`/`note_status="completed"` → `update_run(self.db, run, run.status, state, run.error_message)`（保持原状态不变） |
| `_to_dict(note)` | 202 | 返回 id / user_id / session_id / source_run_id / note_type / title / content / tags / metadata / created_at / updated_at |

**表约束（`Note` 模型）**

- `__table_args__`：`UniqueConstraint("user_id", "source_run_id", name="uk_note_source")`、`Index("idx_user_note_type", "user_id", "note_type")`
- `content: MEDIUMTEXT`，`tags: JSON`，`metadata_json` 列名是 `metadata`，时间默认 `_unix_ts`。

## 流程与对比

**两层幂等**

| 层 | 做什么 | 防什么 |
| --- | --- | --- |
| 应用层 | `query(Note).filter(user_id==…, source_run_id==…).first()` 有就返回旧记录 | 重复调模型、重复插入 |
| 数据库层 | `uk_note_source` 唯一约束 | 并发下两个请求都查不到、都去 insert 的竞态 |

**为什么回写只放两个字段**

- `note_id`：前端拿到它能跳详情 / 后续引用。
- `note_status`：`"completed"` 表示归档完成。
- 不放 `content`：正文只放一份（`notes.content`），state 里存指针，避免双份不同步与状态膨胀。

**`update_run` 的细节**

- `state["note_id"]` 写进 `state_json` 后调用 `update_run(self.db, run, run.status, state, run.error_message)`；
- 传的 status 是 `run.status`（保持原值，不会因为归档把 `waiting_answer`/`completed` 改成别的）。
- `update_run` 只在 `status == "completed"` 且 `completed_at is None` 时补 `completed_at`。

## 常见误区

- **以为“保存”需要先 `db.commit()` 再写 state**：同一个 session，`commit` 后 `refresh(note)` 拿到 `note.id`，再调回写（回写内部也会 commit）。
- **用 `note_id` 作幂等键**：那要靠自增 ID 才知道重复，晚了；正确是业务键 `(user_id, source_run_id)`。
- **回写时把 status 覆盖成别的值**：应保持 `run.status`。
- **`metadata` 列名写错**：ORM 属性叫 `metadata_json`，数据库列名是 `metadata`。

## 自测（带答案）

1. **`save_learning_quiz_note` 的五个关键字参数？**
   答：`user_id`、`session_id`、`source_run_id`、`archive`、`note_type=None`。
2. **重复保存时会发生什么？**
   答：查到已有 note，跳过插入（打印「笔记已存在」），继续执行回写，返回已有笔记的 dict。
3. **回写用哪个状态值？**
   答：`run.status`（原状态），而不是强行改成 `completed`。
4. **`Note` 的唯一约束叫什么？包含哪些列？**
   答：`uk_note_source`，`(user_id, source_run_id)`。

## 面试题

**Q：为什么幂等不放在 `NoteArchiveService` 而要放在 `NoteService`？**

A：`NoteArchiveService` 是「生成」（贵、慢、可能失败），`NoteService` 是「保存」。幂等应该落在保存这一层：生成可重复，落库只能一次。这样即便前面重试生成了两次，最终也就一条笔记。

**Q：并发两次请求，都查不到已有笔记，然后都 insert，会怎样？**

A：第二条 insert 会触发 `uk_note_source` 唯一约束报错。生产做法可改为 `INSERT ... ON CONFLICT DO NOTHING` 再回查，或捕获 IntegrityError 后查询已有记录返回——保证用户可重复点击不出错。

**Q：为什么把 `note_status` 放在 `state_json` 里，而不是在 notes 表加一列？**

A：`note_status` 描述的是「工作流这一步做得怎么样」，属于运行状态，放 `workflow_runs`；笔记表只关心笔记本身。前端展示「是否已生成」时看 run 的 state 即可。
'''

FILES["07-note-handoff-wiring.md"] = r'''# 07 把笔记智能体接到 A2A 派发链上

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
'''

FILES["08-retry-design.md"] = r'''# 08 自动重试机制设计：什么时候该重试，什么失败不要重试

> **一句话说清**：只对「再试一次就好」的可恢复故障重试，最多执行 2 次；业务逻辑错误不重试；重试组件只管「再试一次」，不碰数据库、不碰业务状态。

## 要解决的问题

- LLM 调用可能超时、网络抖动、返回的 JSON 格式不对——这些是**瞬时故障**，第二次往往就好了。
- 参数错误、状态判断错、权限不够——这些是**业务错误**，重试一万次也一样，白烧钱、拖慢接口。
- 重试逻辑散落在各节点里 → 每个节点写一遍 try/except；重试计数没地方记，失败后无法排查。

## 知识地图

```
核心问题：有些失败「再试一次就好」
  ├─ 要重试：可恢复故障（模型超时 / 网络抖动 / JSON 格式错误）
  └─ 不重试：业务逻辑错误（参数错误 / 状态判断错 / 权限不够）
设计边界：单次自动重试（最多执行 2 次）
职责划分：RetryExecutor（只负责再试一次）｜WorkflowRunService（落库和失败标记）｜LearningWorkflowService（业务决策）
```

## 核心概念

| 角色 | 只负责 | 不负责 |
| --- | --- | --- |
| `RetryExecutor` | 「再试一次」这个动作本身 | 不懂数据库、不懂业务状态 |
| `WorkflowRunService` | 运行记录的落库和失败标记（`mark_failed`） | 不管该不该重试 |
| `LearningWorkflowService` | 业务决策：哪些节点要重试（出题/评分节点接入） | 不管 retry 的具体实现 |

**设计边界：为什么是「最多 2 次」**

- 偶发失败，第二次成功率已经很高；
- 持续性失败（模型崩了、配置错了）重试多少次都没用；
- 2 次是性价比最高：覆盖 80% 高频瞬时场景，不为未来不确定性过度设计。

## 流程与对比

**RetryExecutor 的设计（五个要点）**

1. **策略**：`max_attempts = 2`（第一次执行 + 失败后重试 1 次）。
2. **执行逻辑**：第 1 次尝试 → 成功返回结果；失败 → 记录 `auto_retry_count + 1` → 第 2 次尝试。
3. **状态字段写入 state json**：`auto_retry_count` / `last_auto_retry_node`——**无需改数据库结构**，直接复用现有 state json。
4. **重试来源可替换**：可传入 `retry_operation`（第二次换一种执行方式），默认沿用 `operation`。
5. **结果合并**：`_merge_retry_state(result, state)` 把重试元信息带回业务状态。

**失败落库：`mark_failed`**

当 `RetryExecutor` 重试失败后，由**业务层**调用此方法：

```
写入字段：status = "failed" / failed_node / last_error
结合自动重试字段，排查时一眼可见：
  卡在哪步 / 什么错误 / 是否尝试过 / 重试在哪个节点
```

**接入方式：出题和评分节点完全对齐**

| 节点 | `node_name` | 包裹的 operation |
| --- | --- | --- |
| 出题 | `"generate_quiz"` | `self._generate_quiz_state(run.run_id, state)` |
| 评分 | `"evaluate_answer"` | `self._evaluate_answer_state(run.run_id, answers)` |

**核心收获（三条）**

1. 把横向能力抽成全局组件（`RetryExecutor` 可跨业务复用）；
2. 通用组件不碰数据库、不碰业务状态，才能真正业务复用；
3. 失败落库交给最懂业务的那一层处理。

## 常见误区

- **什么异常都无脑重试**：业务错误（参数/权限/状态）重试没有意义，还会放大开销、掩盖真正的问题。
- **无限重试 / 退避很复杂**：本章刻意只做单次；要退避、要分类，等有明确需求再加。
- **在 RetryExecutor 里写数据库**：它不该有 db session、不该 commit；它只改 `state` 字典里的两个计数键。
- **重试失败后不落库**：只抛异常会留下一堆没有失败记录的 run。
- **以为重试是「换个节点再跑」**：重试是同一请求内再执行一次 operation，不是流程重放。

## 自测（带答案）

1. **哪两类失败分别该 / 不该重试？**
   答：该重试——模型超时、网络抖动、JSON 格式错误等可恢复瞬时故障；不该重试——参数错误、状态判断错、权限不够等业务逻辑错误。
2. **为什么最多 2 次？**
   答：偶发失败第二次成功率已高；持续性失败重试更多也没用；2 次性价比最高、覆盖 80% 高频场景，不过度设计。
3. **三个角色各管什么？**
   答：`RetryExecutor` 只负责再试一次；`WorkflowRunService` 负责落库和失败标记；`LearningWorkflowService` 负责业务决策（哪些节点要重试）。
4. **重试元信息写在哪两个字段？**
   答：`auto_retry_count` 与 `last_auto_retry_node`，写在 `state`（最终进 `state_json`），不需要改库表。
5. **重试彻底失败后写哪三个字段？**
   答：`status="failed"`、`failed_node`、`last_error`。

## 面试题

**Q：为什么 `RetryExecutor` 不直接调用 `mark_failed` 落库？**

A：职责分离。`RetryExecutor` 是跨业务复用的通用组件，它不该依赖 Session、不该知道 `workflow_runs` 表；失败落库需要业务上下文（run、failed_node、error），交给业务层 `LearningWorkflowService` 在捕获异常后调 `WorkflowRunService.mark_failed` 更合适。

**Q：如何判断哪些错误该重试？**

A：按「重试能不能改变结果」判断——瞬时性/随机性错误（超时、网络、限流、临时 5xx、模型输出偶发 JSON 解析失败）可以重试；确定性错误（参数校验失败、权限不足、状态不合法、业务规则拒绝）不该重试。实现上通常要按异常类型/错误码分类；本实现用 `except Exception` 统一重试一次，是简化版，可继续改进。

**Q：如果不做重试，最坏会怎样？**

A：一次模型超时就让整条 `submit_answer` 失败，还留下 `failed` 状态；用户重新提交是手工重试——体验差、且可能重复提交。自动重试一次能覆盖大部分偶发故障，减少对用户的暴露。
'''

FILES["09-retry-executor-code.md"] = r'''# 09 RetryExecutor 与 mark_failed：代码逐段

> **一句话说清**：`retry_service.py` 只有 56 行：一个 `RetryPolicy(max_attempts=2)` + `RetryExecutor.run` 循环 try/except + `_merge_retry_state`；业务层 `LearningWorkflowService` 用它在出题/评分两处包住 operation，失败后 `mark_failed`。

## 要解决的问题

- 重试的通用 loop 怎么写才干净：不碰 db、不碰业务异常、可被任何节点复用。
- 重试计数怎么带出来：`state` 是 dict，改了它，最后结果里要有这两个字段。
- 什么时候放弃：最后一次还是失败就原样抛出，让业务层决定落库 + 报 500。

## 知识地图

```
app/services/retry_service.py (56 行)
  ├─ RetryPolicy (frozen dataclass): max_attempts = 2
  └─ RetryExecutor
       ├─ run(*, state, node_name, operation, retry_operation=None, policy=None) -> T
       └─ _merge_retry_state(result, state)

app/services/learning_workflow_service.py
  ├─ start():  RetryExecutor.run(state=state, node_name="generate_quiz", operation=lambda: self._generate_quiz_state(...))
  └─ submit_answer(): RetryExecutor.run(state=state, node_name="evaluate_answer", operation=lambda: self._evaluate_answer_state(...))

app/services/workflow_run_service.py
  └─ mark_failed(db, run, state, failed_node, error_message): state→failed, failed_node, last_error; update_run(..., "failed", ...)
```

## 核心概念

```python
@dataclass(frozen=True)
class RetryPolicy:
    """自动重试策略。"""
    max_attempts: int = 2

class RetryExecutor:
    @staticmethod
    def run(*, state, node_name, operation, retry_operation=None, policy=None) -> T:
        retry_policy = policy or RetryPolicy()
        max_attempts = max(1, retry_policy.max_attempts)
        current_operation = operation
        for attempt in range(max_attempts):
            try:
                result = current_operation()
                if isinstance(result, dict):
                    RetryExecutor._merge_retry_state(result, state)
                return result
            except Exception:
                if attempt >= max_attempts - 1:
                    raise
                state["auto_retry_count"] = int(state.get("auto_retry_count") or 0) + 1
                state["last_auto_retry_node"] = node_name
                current_operation = retry_operation or operation
        return current_operation()
```

| 细节 | 说明 |
| --- | --- |
| `max(1, ...)` | 防 `max_attempts=0` 时不执行直接 return；至少尝试一次 |
| `attempt >= max_attempts - 1` | 最后一次失败直接 `raise`，不再记计数（计数只在「还有下一次」时 +1） |
| `retry_operation or operation` | 第二次可以换一个更轻/降级的执行体（本仓库未用到，接口预留） |
| `isinstance(result, dict)` | 只有返回 dict 才合并重试元信息；返回别的类型也能用 |
| `_merge_retry_state` | `for key in ("auto_retry_count", "last_auto_retry_node"): if key in state: result[key] = state[key]` |

## 流程与对比

**`start()` 里的接入（第 154–162 行）**

```python
try:
    final_state = RetryExecutor.run(
        state=state, node_name="generate_quiz",
        operation=lambda: self._generate_quiz_state(run.run_id, state),
    )
except Exception as exc:
    WorkflowRunService.mark_failed(self.db, run, state, "generate_quiz", str(exc))
    raise_error(code=500, message=f"生成学习题目失败: {exc}")
```

**`submit_answer()` 里的接入（第 202–210 行）**

```python
try:
    final_state = RetryExecutor.run(
        state=state, node_name="evaluate_answer",
        operation=lambda: self._evaluate_answer_state(run.run_id, answers),
    )
except Exception as exc:
    WorkflowRunService.mark_failed(self.db, run, state, "evaluate_answer", str(exc))
    raise_error(code=500, message=f"学习答案评分失败: {exc}")
```

**`mark_failed`（`workflow_run_service.py` 第 75–88 行）**

```python
failed_state = dict(state)
failed_state["status"] = "failed"
failed_state["failed_node"] = failed_node
failed_state["last_error"] = error_message
return WorkflowRunService.update_run(db, run, "failed", failed_state, error_message)
```

- 行级状态：`WorkflowRun.status = "failed"`、`error_message = ...`、`state_json` 里多 `failed_node` / `last_error`。
- 出题失败时 `state` 里可能有 `auto_retry_count`（重试过则 >0），最终一起进 `state_json`。

**要注意的代码事实**

- `except Exception` 不分类：参数错误、权限错误等业务异常也会被重试一次（与设计稿「业务错误不重试」有偏差）。
- 没有 sleep/backoff，两次尝试紧挨着发生；没有日志打印重试事件。
- `state` 的 Pydantic 模型 `LearningWorkflowState` 没有声明 `auto_retry_count` / `last_auto_retry_node` 字段——它们靠 dict 传递和 `_merge_retry_state` 复制回最终 dict；是否进入 `state_json` 取决于 `final_state` 的内容。
- 仓库里没有 RetryExecutor 的单元测试（只有 `tests/test_smoke.py`）。

## 常见误区

- **以为 `for attempt in range(2)` 是重试 2 次**：其实是「一共执行 2 次」= 首次 + 重试 1 次。
- **以为计数会在第二次失败时也 +1**：不会——最后一次失败直接 raise；`auto_retry_count` 表示「已经重试过的次数」。
- **忘记 `raise_error`**：业务层 catch 后不仅要 `mark_failed`，还要把异常转成 500 响应，否则用户拿到正常返回却其实失败了。
- **把 `retry_operation` 当必填**：有默认 None。

## 自测（带答案）

1. **`RetryPolicy.max_attempts` 默认多少？**
   答：2。
2. **`auto_retry_count` 在哪儿自增？**
   答：`except Exception` 分支里，且只在「不是最后一次」时自增：`state["auto_retry_count"] = int(state.get("auto_retry_count") or 0) + 1`。
3. **`_merge_retry_state` 做哪两件事？**
   答：把 `auto_retry_count`、`last_auto_retry_node` 从 `state` 复制到 `result`（仅当 state 里存在时）。
4. **`mark_failed` 改了 run 的哪几个地方？**
   答：`run.status="failed"`、`run.error_message=error_message`、`state_json` 写入 `status/failed_node/last_error`。
5. **这个实现和设计稿哪点不一致？**
   答：设计说不重试业务逻辑错误，代码 `except Exception` 一律重试一次；也没有退避/日志。

## 面试题

**Q：`RetryExecutor.run` 为什么用关键字参数（`*`）？**

A：调用处可读、不容易把 `state` 和 `node_name` 顺序传错；也给未来扩展留位置。同时 `operation` 是 lambda，参数位置容易搞混，关键字强制命名。

**Q：如果想让重试「只对超时和 JSON 解析错误生效」，怎么改？**

A：给 `RetryExecutor.run` 加 `retry_on: tuple[type[Exception], ...]` 或 `should_retry(exc) -> bool` 参数，except 里 `if not should_retry(exc): raise`；业务层传 `(TimeoutError, json.JSONDecodeError)`。这不改变其他调用方。

**Q：重试时为什么还要对 `result` 调 `_merge_retry_state`？**

A：LangGraph 的节点返回的是新 dict（状态更新），而 `RetryExecutor` 改的是调用前的那份 `state` dict。若结果 dict 里没有这次重试写下的计数，最终落库的 `state_json` 就看不到「重试过」；合并一次，把两个元信息带进结果。
'''

FILES["10-dispatch-architecture.md"] = r'''# 10 总控路由接力调度架构：专家解耦 · 统一派发 · 可扩展

> **一句话说清**：专家智能体之间**不能**直接互相调用；它们只产出「接力意图」（A2A 信封），由 dispatcher 做规则裁判、`A2AHandoffService` 统一组织执行、总控只当触发入口。

## 要解决的问题

- 评分节点如果直接 `import NoteService` 并调用，依赖就长进了业务节点；以后每个节点都互相调，依赖越来越乱。
- 「能不能交给下一个 Agent」和「怎么把活交给它」是两件事，混在一起很难测、也很难扩展。
- 新加一个下游 Agent（比如出题→复习计划）不想改主流程。

## 知识地图

```
核心问题与解法
  问题：专家智能体之间不能直接互相调用，否则依赖会越来越乱
  解法：专家只产出「接力意图」，由总控和派发层统一调度
  比喻：运动员只管交接棒，裁判和赛道组织者决定能不能接、怎么接

第一步  评分节点产出 A2A 信封（只表达意图，不直接调用）
第二步  dispatcher.py（裁判）—— 只回答「能不能接力」
第三步  A2AHandoffService（组织者）—— 负责「怎么接力」
第四步  总控 OrchestratorService 触发派发入口 —— 保持轻量
```

## 核心概念

**第一步：评分节点产出 A2A 信封（只表达意图，不直接调用）**

| 字段 | 值 | 含义 |
| --- | --- | --- |
| `from_agent` | `learning_evaluator` | 谁发的 |
| `payload_type` | `weak_points` | 传的是什么 |
| `payload` | `{score, weaknesses, review}` | 下游需要的数据 |
| `next_agent` | `note_archiver` | 建议接给谁（有薄弱点时） |
| `confidence` | `0.9` | 可信度 |

信封只是「建议下一步」，**并不真的调用**笔记服务。

**第二步：`dispatcher.py`（裁判）—— 只回答「能不能接力」**

三道闸门，依次校验：

1. 置信度够不够？（`confidence >= 0.6`）
2. 有没有建议的 `next_agent`？
3. 接力路线在白名单里吗？

三关全过 → 返回 `next_agent` 名称（放行）；任一关不过 → 返回 `None`（拦截）。**职责纯粹：只做规则判断，不做业务调用。**

**第三步：`A2AHandoffService`（组织者）—— 负责「怎么接力」**

1. 检查有没有 A2A 信封 → 没有则返回 `skipped`
2. 信封格式是否合法 → 不合法返回 `blocked`
3. 调用 dispatcher 做闸门校验 → 不放行则返回 `skipped`/`blocked`
4. 从注册表 `handlers` 查找目标 Agent 的处理器 → 有则执行，没有则返回 `pending`

**注册表机制**：后续新增智能体，只需注册 handler，主流程完全不用改。

**第四步：总控（`OrchestratorService`）触发派发入口**

- 在提交答案的路由中，先完成评分，再调用总控的派发方法；
- 总控只是把 `a2a_envelope` 交给统一派发服务，不写业务判断；
- 总控保持轻量，派发逻辑不散落在各个业务服务里；
- 响应中新增 `handoff_result` 字段，前端可看到派发状态（`status: "pending", next_agent: "note_archiver"`…）。

## 流程与对比

**架构价值总结（五条）**

| # | 价值 |
| --- | --- |
| ① | 专家 Agent 只表达接力意图 → 解耦 |
| ② | dispatcher 只做规则判断 → 职责单一 |
| ③ | A2AHandoffService 统一派发 → 支持扩展 |
| ④ | 总控只做触发入口，不堆业务判断 → 保持轻量 |
| ⑤ | 新增链路沿用同一套模式，无需改动已有代码 |

**四层的职责对照**

| 层 | 角色 | 输入 | 输出 | 不该做什么 |
| --- | --- | --- | --- | --- |
| 专家（评分节点） | 产意图 | state | `a2a_envelope` | 不调用下游服务 |
| dispatcher | 裁判 | 信封 | `next_agent` / `None` | 不写业务、不调服务 |
| A2AHandoffService | 组织者 | 信封 + context | `dispatched` / `pending` / `failed` / `skipped` / `blocked` | 不做路由规则（交给 dispatcher） |
| OrchestratorService | 触发入口 | state + user_id | 同步结果或 `pending` | 不写业务判断 |

## 常见误区

- **让评分节点直接 import 并调用 `NoteArchiveService`** → 专家之间直连，网状依赖。
- **把白名单/阈值校验写进总控或 handler** → 规则散落，测不动；要放 dispatcher。
- **让 dispatcher 去执行业务** → 裁判只回答「能不能」，不干事。
- **每加一个 Agent 就改 `dispatch` 主流程** → 应只加 handler 并注册。
- **总控里塞业务判断** → 总控保持轻量，只管触发与后台任务安排。

## 自测（带答案）

1. **A2A 信封的五个字段分别代表什么？**
   答：`from_agent` 谁发的、`payload_type` 传的是什么、`payload` 下游数据、`next_agent` 建议接给谁、`confidence` 可信度。
2. **dispatcher 的三道闸门？**
   答：① 置信度够不够；② 有没有建议的 `next_agent`；③ 接力路线在白名单里吗。
3. **`A2AHandoffService.dispatch` 的四种拒绝/未完成状态？**
   答：`skipped`（无信封/无建议）、`blocked`（格式非法或校验拦截）、`pending`（handler 未注册）、`failed`（handler 执行异常）；成功是 `dispatched`。
4. **为什么说 dispatcher 是「裁判」，A2AHandoffService 是「组织者」？**
   答：dispatcher 只做规则判断返回能不能接；组织者负责查 handler、执行、返回派发状态。
5. **新增一个下游 Agent，最少要改哪里？**
   答：写一个 handler 并 `register_handler`，把其 `next_agent` 名称放进白名单（如需要）；主流程 `dispatch` 不改。

## 面试题

**Q：为什么要把「判断能不能」和「执行怎么接力」拆成两个组件？**

A：两个变化频率和测试方式不同。dispatcher 是纯函数（输入信封 → 输出名字或 None），可以写表驱动单测；A2AHandoffService 涉及查表、调 handler、异常兜底，是执行编排。拆开后各自简单、职责清晰，也方便替换。

**Q：这个架构里「置信度」的作用是什么？**

A：低置信度的建议不应该被自动执行——`confidence < 0.6` 直接拦截（例如评分节点无薄弱点时 `confidence=0.4`、`next_agent=None`）。它是「专家对自己建议有没有把握」的声明，调度层据此做风险控制。

**Q：总控只当触发入口，会不会太薄？**

A：总控还有「路由」的职责：决定这个请求是走聊天流、工作流，还是无需派发；并负责把后台任务挂上。它不承载业务判断（比如该不该派给 note_archiver 由信封 + dispatcher 决定），这是有意的薄——越薄越稳定，加链路时不用改它。
'''

FILES["11-orchestrator-dispatch-code.md"] = r'''# 11 总控派发与路由：OrchestratorService 代码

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
'''

FILES["12-summary.md"] = r'''# 12 总结：学习模式全链路，从资料到大复习闭环

> **一句话说清**：资料导入变成知识库（RAG）→ 学测工作流出题/作答/评分 → A2A 信封派发给笔记智能体 → 笔记落库并回写状态 → 学习成果可追溯可复习——这条链的每一段都在前几章铺好，这一章补上最后的「归档 + 韧性 + 调度」。

## 要解决的问题

- 前面各章分别解决了「检索」「工作流」「协作」「路由」，但没有连成用户可感知的闭环：学完测完，什么也没留下。
- 链路长 → 任何一步失败整条断掉，需要「重试 + 失败可查」。
- 组件多了 → 谁调谁要立规矩，否则依赖成网。

## 知识地图

```
资料导入           RAG 知识库：上传 → 解析 → 切块 → 向量化 → Qdrant + MySQL
   ↓
对话/学习入口      总控路由：关键词快筛 → 语义兜底 → 工作流 or 聊天
   ↓
学测工作流         LangGraph：generate_quiz → [interrupt] wait_user_answer → evaluate
   ↓
评分产出            score / evaluation / weaknesses / review + A2A 信封（next_agent=note_archiver）
   ↓
A2A 派发            dispatcher 三闸门 → A2AHandoffService → handler(note_archiver)
   ↓
笔记归档            NoteArchiveService：state → 四段 Markdown + 标题/标签/metadata
   ↓
落库 + 回写          NoteService：幂等保存 notes → state.note_id / note_status=completed
   ↓
可复习             笔记列表（按用户/类型/标签） → 下一步复习计划
```

## 核心概念

| 篇章 | 关键词 | 一句话 |
| --- | --- | --- |
| 09/10 章 | RAG 知识库 | 资料变成可检索的向量，支撑问答与出题 |
| 11/16 章 | LangGraph 工作流 | State / Node / Edge、interrupt + checkpointer 断点续跑 |
| 12/17 章 | A2A 协议 | 信封（意图）+ dispatcher（裁判）+ handoff（组织） |
| —— 本章 | 笔记归档 | state → Markdown 笔记（四段）→ `notes` 表 |
| —— 本章 | 自动重试 | RetryExecutor：最多 2 次；业务错误不该重试 |
| —— 本章 | 总控派发 | dispatch_a2a_handoff：同步 / BackgroundTasks 后台 `pending` |

## 流程与对比

**这一章三件事，各管一段**

1. **自动重试机制**：`RetryExecutor` 包出题/评分两个节点；失败 `auto_retry_count`、`last_auto_retry_node` 计一次；彻底失败 `mark_failed` 写 `status=failed/failed_node/last_error`。
2. **总控统一派发**：`OrchestratorService.dispatch_a2a_handoff` 只做触发；`dispatcher` 只做规则判断；`A2AHandoffService` 查 handler 并执行；`_handle_note_archiver` 是 note_archiver 的 handler。
3. **笔记归档落库**：`NoteArchiveService` 生成 `{title, content, tags, metadata}`；`NoteService.save_learning_quiz_note` 用 `uk_note_source(user_id, source_run_id)` 幂等保存；回写 `note_id` 与 `note_status`。

**这条链路的开放扩展点**

- 想加「错题讲解」「复习计划」：写 handler → `register_handler` → 加白名单（如需要）。
- 想换模型：`NoteArchiveService(provider=...)` / `get_chat_model`。
- 想换模板：`prompt_template_manager` 里改 note_archiver 的模板。

**与设计稿的差异（如实记录）**

| 设计稿 | 最终代码 |
| --- | --- |
| 「用户点击生成笔记」手动触发 | 没有生成笔记接口/按钮，只有提交后自动派发 |
| 失败支持按节点重试 | 仅请求内 RetryExecutor 自动重试一次；无重试接口 |
| 重试不重业务错误 | `except Exception` 一律重试一次（未分类） |
| 记录重试次数并支持按节点重试 | 有 `auto_retry_count`/`last_auto_retry_node`/`failed_node`/`last_error` |
| 后台派发结果 | 后台任务只 print 日志，不回写 `note_status=failed` |

## 常见误区

- **把整条链路当成同步调用**：提交答案返回时笔记还没生成（`pending`），要刷新/轮询笔记列表。
- **以为重试=万能的可靠性**：最多 2 次、无退避、不分错误类型；它是「够用的最小方案」。
- **以为新增下游要改 dispatch 主流程**：不用，加 handler 即可。
- **以为 `note_status` 有失败态**：当前代码只有 `completed`；失败仅日志可见（缺口）。

## 自测（带答案）

1. **一句话说这条学习闭环？**
   答：资料导入 →（RAG）→ 学测工作流（出题/作答/评分）→ A2A 派发 → 笔记智能体 → 笔记落库并回写状态 → 可复习。
2. **本章三个能力各对应哪个类？**
   答：自动重试→`RetryExecutor`；统一派发→`A2AHandoffService`（由 `OrchestratorService.dispatch_a2a_handoff` 触发）；笔记归档→`NoteArchiveService` + `NoteService`。
3. **幂等键是哪两个字段？**
   答：`user_id` + `source_run_id`（`uk_note_source`）。
4. **重试最多执行几次？失败后写哪三个字段？**
   答：2 次；`status="failed"`、`failed_node`、`last_error`。
5. **哪三个组件只做「规则 / 判断」，不碰业务数据？**
   答：`dispatcher`（规则判断）、`RetryExecutor`（重试动作）、总控的 route（路由）——不碰数据库，不写业务状态。

## 面试题

**Q：如果让你给这条链路画一张架构图，你会分几层？**

A：五层：入口层（总控路由 OrchestratorService）、流程层（LangGraph 学习图：出题/中断/评分）、协作层（A2A 信封 + dispatcher + A2AHandoffService）、能力层（NoteArchiveService 归档 + RetryExecutor 重试）、数据层（workflow_runs / notes / knowledge_chunks / Qdrant）。

**Q：这条链路还能怎么补强？**

A：① 笔记失败态回写 state（`note_status="failed"`）并加手动重试入口；② 重试异常分类（仅瞬时故障）+ 退避；③ 后台任务持久化（队列）；④ 笔记四段必须存在校验（缺段落则重试/模板兜底）；⑤ 前端轮询笔记状态与展示；⑥ 按薄弱点自动生成复习计划（下一个 A2A 下游）。

**Q：从「测完就结束」到「可沉淀、可追溯、可复习」——这三点分别靠什么实现？**

A：可沉淀：独立 `notes` 表 + 幂等保存；可追溯：`source_run_id` 关联 `workflow_runs`，`metadata` 记分数/题量；可复习：四段结构（测评概览/薄弱点总结/错题复盘/复习建议）+ `tags` 来自薄弱点，便于检索。
'''

README = r'''# 学习模式全链路：从测评到笔记的学习闭环

学习模式跑完一次测评，不只是给一个分数：评分 → A2A 信封 → 总控派发 → 笔记智能体 → 笔记落库。这一主题讲清「证据怎么留、失败怎么扛、下一棒怎么交」。

## 篇目

| # | 篇 | 一句话 |
| --- | --- | --- |
| 01 | [为什么学习模式要全链路闭环](01-why-learning-loop.md) | 从「测完就结束」到「可沉淀、可追溯、可复习」 |
| 02 | [笔记智能体做什么](02-note-agent.md) | state → 四段 Markdown + 标题/标签/扩展信息 |
| 03 | [为什么需要独立笔记表](03-note-table.md) | 聊天是流水，笔记是资产；幂等键与状态回写 |
| 04 | [完整执行链路](04-full-chain.md) | 从评分到笔记落库的十步与失败处理 |
| 05 | [NoteArchiveService](05-note-archive-service.md) | 模板 → 调模型 → 清洗 → 补字段 |
| 06 | [NoteService 幂等保存](06-note-service-idempotent.md) | 先查后插 + 唯一约束 + 回写 note_id |
| 07 | [把笔记智能体接到 A2A 派发链](07-note-handoff-wiring.md) | `_handle_note_archiver` 与注册表 |
| 08 | [自动重试机制设计](08-retry-design.md) | 什么失败重试、什么不重试、为什么是 2 次 |
| 09 | [RetryExecutor 与 mark_failed 代码](09-retry-executor-code.md) | 56 行重试组件 + 失败落库 |
| 10 | [总控路由接力调度架构](10-dispatch-architecture.md) | 信封 / 裁判 / 组织者 / 触发入口 |
| 11 | [OrchestratorService 派发与路由](11-orchestrator-dispatch-code.md) | 同步 vs 后台、SessionLocal、三级路由 |
| 12 | [总结](12-summary.md) | 学习闭环全景与待补缺口 |

## 读法

- 01 → 04：先看设计意图与完整链路。
- 02 → 03：笔记智能体做什么、为什么独立表。
- 05 → 07：代码实现（归档服务、幂等保存、A2A handler）。
- 08 → 09：重试设计与代码。
- 10 → 11：总控派发的架构与代码。
- 12：总结与设计稿/代码的差异。

## 主线

```
资料导入(RAG) → 学测工作流(出题→作答→评分) → A2A 信封(next_agent=note_archiver)
  → dispatcher 三闸门 → A2AHandoffService → handler
  → NoteArchiveService(四段 Markdown) → NoteService(幂等+回写) → notes 表
```
'''


def main():
    D.mkdir(parents=True, exist_ok=True)
    for name, text in list(FILES.items()) + [("README.md", README)]:
        (D / name).write_text(text.rstrip("\n") + "\n", encoding="utf-8")
    print("wrote", len(FILES) + 1, "files to", D)


if __name__ == "__main__":
    main()
