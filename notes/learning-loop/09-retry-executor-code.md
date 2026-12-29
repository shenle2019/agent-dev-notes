# 09 RetryExecutor 与 mark_failed：代码逐段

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
