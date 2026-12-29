# 10 总控路由接力调度架构：专家解耦 · 统一派发 · 可扩展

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
