# LangGraph 工作流编排：从单 Agent 到多节点协作

单 Agent 只能「聊」，工作流编排给它装上「施工图」：State 承载数据、Node 承担执行、Edge 决定流转，先用最小闭环把「出题 → 等作答 → 评分」跑通，再用状态表跨请求续跑，最后把真实代码一段段对上。

## 篇目

| # | 篇 | 一句话 |
| --- | --- | --- |
| 01 | [为什么需要工作流编排](01-why-workflow.md) | 单 Agent 缺步骤感，用图补上施工图 |
| 02 | [LangChain、LangGraph 与 Agent](02-langchain-langgraph-agent.md) | 工匠、流水线与带工具包的工匠；State / Node / Edge / END |
| 03 | [第一张图](03-first-graph.md) | 五个要素：State → Node → Edge → END 最小闭环 |
| 04 | [轻量版面试出题智能体](04-lightweight-interview-agent.md) | 两个节点 + 两条条件边 + MessagesState + MemorySaver（workFlow.py 逐段拆） |
| 05 | [状态设计原则](05-state-design-principles.md) | 三类字段、三条铁律、Pydantic |
| 06 | [节点职责划分](06-node-responsibility.md) | 初始化 / 生成 / 工具 / 控制四类节点 |
| 07 | [最小闭环（上）：两次请求](07-minimal-loop-start.md) | HTTP 挂不住，拆成 /start 与 /submit，用「考试」类比 |
| 08 | [状态表与 State 演变](08-minimal-loop-state-table.md) | workflow_runs.state_json + run_id：跨请求的记忆；两张子图与端到端时序 |
| 09 | [最小闭环的代码实现](09-minimal-loop-implementation.md) | state.py → learning.py（四节点）→ service → routes，interrupt/Command 的调用链 |
| 10 | [工作流功能测试](10-workflow-testing.md) | 每段状态迁移都要有断言与负向用例 |
| 11 | [总结](11-summary.md) | 从骨架到规范到分段持久化的一条链 |

## 读法

- 01 → 02 → 03：先把概念和最小可跑图建立起来。
- 04：实战，读懂 workFlow.py 的两个节点、两条条件边与 thread 记忆。
- 05 → 06：状态与节点的工程规范（三类字段、四类节点）。
- 07 → 08 → 09：把学习测评拆成两次请求，靠状态表续跑，再看真实代码怎么落地。
- 10 → 11：怎么测，以及这一章留下的悬念。

## 主线

```
用户请求 → StateGraph(Node: 读 state → 执行 → 写回 state)
  → Edge / Conditional Edge / END
  → /start 出题并落 state_json + run_id
  → /submit/{run_id} 取回 state → 评分 → 点评 → completed
```
