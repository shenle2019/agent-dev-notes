# 学习模式全链路：从测评到笔记的学习闭环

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
