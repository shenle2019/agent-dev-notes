# A2A 协议：让多个 Agent 说同一种外交语言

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
