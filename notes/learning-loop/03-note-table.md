# 03 为什么需要独立笔记表

> **一句话说清**：聊天记录是对话流水，笔记是长期学习资产——它需要自己的表、唯一的幂等键和回写状态。

## 要解决的问题

- 把笔记塞在 `chat_messages.response_payload` 里：消息一删、分页一裁，笔记就没了。
- 用户重复点「生成笔记」→ 重复调模型 → 反复落库 → 一堆重复笔记。
- 笔记生成完了，运行状态里却不知道（`note_id` 没有、`note_status` 没有）——前端没法显示「已生成」。

## 知识地图

```
notes 表（Note 模型）
  ├─ 唯一约束 uk_note_source (user_id, source_run_id)  → 幂等
  ├─ 索引 idx_user_note_type (user_id, note_type)       → 按用户/类型查
  └─ 字段：id / user_id / session_id / source_run_id / note_type / title / content
           / tags / metadata_json / created_at / updated_at
保存成功 → 回写 workflow_runs.state_json：note_id / note_status = "completed"
```

## 核心概念

| 字段 | 类型 | 含义 |
| --- | --- | --- |
| `id` | 自增主键 | 笔记编号 |
| `user_id` | FK `users.id` | 用户编号（数据隔离） |
| `session_id` | 可空 | 来源会话 |
| `source_run_id` | String(64)，索引 | 来源工作流运行 ID —— 幂等键之一 |
| `note_type` | String(64) | 笔记类型（如学习测评笔记） |
| `title` | String(255) | 笔记标题 |
| `content` | MEDIUMTEXT | Markdown 正文 |
| `tags` | JSON 字符串数组 | 知识点标签 |
| `metadata_json` | JSON（列名 `metadata`） | 分数、来源、题量等扩展信息 |
| `created_at` / `updated_at` | Unix 秒 | 创建 / 更新时间 |

**幂等保证**：`UniqueConstraint("user_id", "source_run_id", name="uk_note_source")` —— 一个用户的同一次测评，最多一条笔记。应用层还会先按 `user_id + source_run_id` 查一次，已有就直接返回旧记录。

## 流程与对比

**为什么不能用聊天消息表当笔记表**

| 维度 | 聊天消息 `chat_messages` | 笔记 `notes` |
| --- | --- | --- |
| 用途 | 对话流水（每轮都有） | 学习资产（一次测评一条） |
| 生命周期 | 跟会话，可滚动删除 | 长期保存，可被引用、编辑、删除 |
| 检索 | 按会话分页 | 按用户、按 `note_type`、按标签 |
| 幂等 | 无 | `(user_id, source_run_id)` 唯一 |
| 内容 | `response_text` 拼出来的一段话 | 结构化四段 Markdown |

**状态回写（只回写两个小字段）**

- `state["note_id"] = note.id`
- `state["note_status"] = "completed"`

不把完整笔记正文塞回 `state_json`：状态表只放「指针」，正文在 `notes.content` 里——避免状态膨胀、也避免两处正文不一致。

## 常见误区

- **用标题当唯一键**。标题会重复（「学习测评复盘」），不能当幂等依据；必须是 `(user_id, source_run_id)`。
- **只靠应用层查重，不建唯一约束**。并发两次点「生成笔记」，应用层查重会被穿透；数据库唯一约束是最后防线。
- **把完整笔记内容写回 state_json**。状态表会膨胀，且正文有了两个副本——只回写 `note_id` 与 `note_status`。
- **生成笔记后忘了回写状态**。用户看不到「已生成」，前端按钮一直亮着，误以为失败又点一次。

## 自测（带答案）

1. **笔记表的唯一约束是什么？**
   答：`uk_note_source (user_id, source_run_id)`——同一用户同一次运行只能有一条笔记。
2. **notes 表比 chat_messages 多了什么？**
   答：`title`、Markdown `content`、`tags` JSON 数组、`metadata_json`、`source_run_id`、`note_type`、唯一约束与用户/类型索引。
3. **保存成功后回写哪两个字段？**
   答：`note_id` 和 `note_status="completed"`。
4. **为什么只回写两个字段，不回写正文？**
   答：避免状态表膨胀和正文两处不一致；state 里只保存指针即可。

## 面试题

**Q：幂等要怎么做才可靠？**

A：两层：应用层先按 `(user_id, source_run_id)` 查询，有就返回；数据库层加唯一约束兜底。再进一步可加锁或用 `INSERT ... ON CONFLICT DO NOTHING`，在高并发下也不产生重复。

**Q：为什么笔记要有 `source_run_id`？**

A：可追溯——知道这条笔记来自哪一次测评；也是幂等键（重试不会重复生成）；以后要按测评结果回溯复盘也靠它。

**Q：笔记和运行状态的关系怎么描述？**

A：运行状态是过程数据（每步状态、答案、评分），笔记是沉淀数据（成品）。关系是一对一（`source_run_id` 唯一），state 里只存指针 `note_id`。
