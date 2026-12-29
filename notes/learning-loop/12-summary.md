# 12 总结：学习模式全链路，从资料到大复习闭环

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
