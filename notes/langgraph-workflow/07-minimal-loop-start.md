# 学习工作流最小闭环（上）：两次请求与一套记忆

## 一句话说清

长流程要等用户作答，HTTP 请求挂不住。办法是把流程拆成两次请求：`POST /start` 出题并存状态、返回 run_id；用户作答后 `POST /submit/{run_id}` 读回状态、评分点评。

## 要解决的问题

1. LangGraph 的暂停状态在内存里，怎么跨 HTTP 请求传下去？
2. 为什么必须有一张状态表？
3. start 这一步到底跑了哪几个节点、状态怎么变？
4. 用「考试」类比，每个部件分别是什么？

## 知识地图

```
POST /start
  校验 → 组装初始 state → [prepare_learning_context → generate_quiz]
  → 保存 workflow_runs.state_json → 返回 run_id + quiz（status=waiting_answer）

（用户作答，时长不定）

POST /submit/{run_id}
  读 state → 合并 answers → evaluate → generate_review
  → 更新状态 completed → 返回 score / evaluation / weaknesses / review
```

## 核心概念

| 部件 | 类比 | 职责 |
| --- | --- | --- |
| `POST /start` | 老师发卷子 | 启动流程、生成题目 |
| `quiz` | 试卷 | 承载题目内容 |
| `run_id` | 试卷唯一编号 | 唯一标识一次测评 |
| `POST /submit` | 学生交卷 | 提交答案、触发批改 |
| `evaluate_quiz` | 老师批改 | 逐题评分 |
| `generate_review` | 老师写评语 | 总结与薄弱点 |
| `workflow_runs` 表 | 档案柜 | 保存 `state_json`，按 run_id 取回 |

## 流程与对比

**start 图（2 个节点，顺序执行）**

| 节点 | 职责 |
| --- | --- |
| `prepare_learning_context` | 规范化题目数量、准备上下文、更新状态 |
| `generate_quiz` | 调 LLM 生成题目，把 `status` 置为 `waiting_answer` |

**state 从提交到完成的变化**

```
启动前：{user_id, session_id, request_text: "出 5 道 Python 闭包题",
         question_count: 5, status: "created", provider: "deepseek"}

启动后：+ quiz {title, questions:[{id,type,question,options,points}]}
        status = "waiting_answer"  → 序列化写入 workflow_runs.state_json
```

**为什么是两张子图（而不是一张图跑到底）**

- 一张图跑到「等用户作答」时，进程无法挂起几分钟甚至几天等 HTTP 之外的输入。
- 所以本阶段用「两个分散的图 + 数据库状态」的最小方案先跑通：
  - 启动子图：`prepare_learning_context → generate_quiz`；
  - 提交子图：`evaluate_quiz → generate_review → prepare_note_archive`；
  - 两张图通过 `workflow_runs.state_json` 与 `run_id` 接起来。

## 常见误区

- **把 state 存在进程变量里**：请求结束就丢，多实例还不共享。
- **认为用户提交后是从头重新出题**：错，必须凭 run_id 读回原状态，不能重新生成题目。
- **忘记把 `status` 更新为 waiting_answer**：提交时无法判断流程处于哪一步。
- **把 start 图做成「出题 + 评分」一起**：评分要用到用户答案，此时还没有。

## 自测（带答案）

1. 为什么要两次请求而不是一次？
   答：中间要等用户作答（时长不定），HTTP 不能长期挂起；拆成 start / submit 两段，用数据库存状态。
2. `workflow_runs` 表存什么、凭什么取？
   答：存序列化后的 `state_json`（题目、答案、评分等）；凭 `run_id` 取回。
3. start 图有哪两个节点？
   答：`prepare_learning_context`、`generate_quiz`。
4. start 之后 state 多了什么、status 变成什么？
   答：多了 `quiz` 字段，status 从 `created` 变成 `waiting_answer`。

## 面试题

1. **长流程工作流中，等待用户输入的中断怎么处理？**
   答：最小方案是拆两段请求 + 外部状态表；进阶方案是 LangGraph 原生 `interrupt()` + checkpointer，在同一个图里暂停并恢复。
2. **`run_id` 由谁生成、在哪些地方使用？**
   答：服务层启动时生成（uuid）；用来做 checkpointer 的 thread_id、写 `workflow_runs` 主键、提交/查询接口的路由参数，以及聊天消息的 request_id 前缀。
