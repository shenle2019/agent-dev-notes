# 06 NoteService：幂等保存与状态回写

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
