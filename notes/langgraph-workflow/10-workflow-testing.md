# 工作流功能测试：一条链路怎么验

## 一句话说清

工作流测试不只看「能不能跑」，要按状态机的每一段验：启动拿到什么、状态有没有存对、提交能不能接上、非法输入是否被挡住。

## 要解决的问题

1. 一条工作流从头到尾要验哪些检查点？
2. 「等用户作答」这一步怎么测？
3. 状态持久化出错最容易在哪儿露馅？
4. 哪些是必须的负向用例？

## 知识地图

```
启动：POST /start  → 200，返回 run_id / status=waiting_answer / quiz
  → 断言 quiz 结构：title、questions 非空、每题 id / type / question / points
  → 断言数据库：workflow_runs 有这条记录且 state_json 含 quiz

提交：POST /submit/{run_id} → 200
  → 断言 score 在 0–100、items 数量与题目数一致、weaknesses 是列表、review 非空

负向：不存在的 run_id / 状态不是 waiting_answer / 非本人 run_id / 空答案
```

## 核心概念

| 检查点 | 断言什么 |
| --- | --- |
| 入参校验 | session_model 必须为 0 等约束 |
| 出题质量 | 题目数量 = 请求数量；题型在 radio / checkbox / textarea 内；options 对选择题非空 |
| 状态流转 | 启动后 `waiting_answer`，提交后 `completed` |
| 持久化 | `workflow_runs.state_json` 与内存返回一致；用新数据库会话能读回 |
| 幂等 / 防重复 | 已完成的 run 再提交要被拒绝 |
| 失败路径 | LLM 返回非 JSON、网络异常 → 状态变为 failed 且消息可读 |

## 流程与对比

**最薄的一层：图级测试**

```python
def test_start_returns_quiz():
    state = LearningWorkflowService(db).start(user_id=1, session_id=1,
                                              request_text="出 5 道闭包题")
    assert state["status"] == "waiting_answer"
    assert 1 <= len(state["quiz"]["questions"]) <= 5
    assert state["run_id"]

def test_submit_completes_run():
    out = LearningWorkflowService(db).submit_answer(1, run_id, answers)
    assert out["status"] == "completed"
    assert 0 <= out["score"] <= 100
```

**必须补的负向用例**

| 场景 | 期望 |
| --- | --- |
| run_id 不存在 | 404「工作流记录不存在」 |
| run_id 属于别人 | 同样 404（按 user_id 过滤，不泄露存在性） |
| 状态不是 waiting_answer | 拒绝提交，不重复评分 |
| 答案缺题 | 评分 prompt 仍要能跑，或明确报错 |

## 常见误区

- **只测「有没有返回」**：要断言数据结构、状态值和落库记录。
- **只看内存 state 不看库**：持久化 bug 往往在多会话 / 重启后才暴露。
- **跳过负向用例**：重复提交、越权提交、非法状态是线上最常见的坑。
- **用真实 LLM 做单元测试**：会慢、会漂；图逻辑用 stub LLM，再另做一次真机冒烟。

## 自测（带答案）

1. 工作流测试的第一层该测什么？
   答：图级：直接调服务层 `start` / `submit_answer`，断言状态、返回结构、持久化。
2. 为什么「重复提交」要专门测？
   答：状态机只允许从 waiting_answer 迁移，重复提交若没拦住，会导致重复评分、重复归档。
3. 如何测「等用户作答」？
   答：不测等待本身，测状态停在 waiting_answer 且能凭 run_id 取回；真正的中断式恢复用原生 interrupt 后再测 resume 路径。
4. LLM 调用怎么做到可测？
   答：节点接受注入的 llm 对象；测试传入假的 llm 返回固定 JSON，再做少量真模型冒烟。

## 面试题

1. **你怎么测试一个多阶段的工作流？**
   答：分三层：节点函数单测（给固定 state 断言返回值）；图级集成测（跑 start/submit，断言状态迁移与持久化）；端到端（接口 + 真模型冒烟）。同时覆盖负向：非法状态、越权、异常降级。
2. **状态机的好处如何体现到测试上？**
   答：状态字段是可断言的契约，每一步都有明确的「前状态 → 后状态」；非法迁移被拒绝本身就是用例。
