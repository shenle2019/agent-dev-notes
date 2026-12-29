# 05 NoteArchiveService：把 state 变成结构化笔记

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
