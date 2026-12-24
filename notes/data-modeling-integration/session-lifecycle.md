# 会话生命周期：创建、改名、删除与级联清理

## 一句话说清

删一个会话不是 `DELETE FROM sessions WHERE id=?` 一句：要**先摸清它挂了哪些资源**，删消息、删面试、删资源、删会话，最后再去删对象存储里的文件。

## 要解决的问题

1. 新建会话时标题从哪来？
2. 改了标题，怎么确认这个会话属于当前用户？
3. 删除会话后，它的聊天记录、面试记录、上传的资源怎么办？
4. 删除时要不要先删对象存储里的文件？失败了怎么办？
5. 接口应该返回什么，才能知道删了多少？

## 知识地图

- 路由：`POST /sessions`、`PUT /sessions/{id}?session_model=`、`DELETE /sessions/{id}?session_model=`、`GET /sessions`
- 归属校验：`get_session_or_404`（id + user_id，可带 session_model）
- 级联：`_collect_resource_ids` 从 segments 里取 `resource_id`
- 顺序：删资源 / 删面试 / 删消息 / 删会话 → `commit` → 删对象存储中的文件
- 返回：`deleted_messages`、`deleted_interviews`、`deleted_resources`

## 创建会话

```python
@router.post("", response_model=StandardResponse)
def create_session(payload: SessionCreateRequest, db: DBSession, current_user: CurrentUser):
    session = SessionService.create_session(db=db, user_id=current_user.id, payload=payload)
    return StandardResponse(code=0, message="会话创建成功", data=SessionCreateResponse(...))
```

- `SessionCreateRequest`：`title` 必填（1–255 字符）、`session_model` 默认 1、范围 0–2。
- 入库前 `title.strip()`，防止全是空格。
- 响应里的 `session` 与列表项 `SessionItem` 同构：`id / session_model / title / created_at`。

## 改名与归属校验

```python
def get_session_or_404(db, session_id, user_id, session_model=None) -> SessionModel:
    stmt = select(SessionModel).where(SessionModel.id == session_id, SessionModel.user_id == user_id)
    if session_model is not None:
        stmt = stmt.where(SessionModel.session_model == session_model)
    session = db.scalars(stmt).first()
    if not session:
        raise_error(code=404, message="会话不存在")
    return session
```

- 所有操作（改名、查消息、发消息、删除）都先过这一步：**不存在 → 404「会话不存在」**，不区分「不存在」还是「不是你的」。
- `session_model` 作为可选过滤：传了就必须匹配，防止拿错模式的 id 操作。

## 删除：一次事务里的四件事

```python
def delete_session(db, user_id, session_id, session_model=None):
    _ensure_session_belongs_to_user(db, user_id, session_id, session_model)
    message_ids = db.scalars(select(ChatMessage.id).where(ChatMessage.session_id == session_id)).all()
    # 1) 从该会话所有消息的 request_segments / response_segments 里收集 resource_id
    resource_ids = _collect_resource_ids(db, message_ids)
    resources = db.scalars(select(Resource).where(Resource.id.in_(resource_ids), Resource.user_id == user_id)).all()
    resource_paths = [r.storage_path for r in resources]
    # 2) 删资源、面试、消息、会话
    for r in resources: db.delete(r)
    db.execute(delete(Interview).where(Interview.session_id == session_id))
    db.execute(delete(ChatMessage).where(ChatMessage.session_id == session_id))
    db.delete(session); db.commit()
    # 3) 事务提交后再删对象存储里的文件（失败只记 warning）
    _delete_storage_objects(resource_paths)
    return {"deleted_messages": ..., "deleted_interviews": ..., "deleted_resources": ...}
```

要点：

- **资源名单要从消息的分段 JSON 里取**（`request_segments` / `response_segments` 中的 `resource_id`），而不是猜。
- 只有属于当前用户的资源才会被列入删除范围（`Resource.user_id == user_id`）。
- 面试按 `session_id` 删；消息按 `session_id` 删；会话最后删——**顺序就是依赖方向**。
- `db.commit()` 成功后才去删对象；对象删除失败不回滚数据库，只 `main_logger.warning(...)`。
- 返回删除数量供前端提示「已删除 N 条消息、M 场面试、K 个资源」。

## 删除接口的返回

```json
{
  "message": "会话删除成功",
  "session_id": 12,
  "deleted_messages": 34,
  "deleted_interviews": 2,
  "deleted_resources": 5
}
```

## 前端删除的配合

1. 弹确认框 → 调 `deleteSession(id, sessionModel)`。
2. 从列表里移除该项，并 `delete` 掉以该会话 id 为 key 的消息缓存。
3. 如果删的是当前打开的会话 → 自动切到列表中下一个并重新加载消息。

## 流程与对比

| 删除对象 | 怎么删 | 为什么 |
| --- | --- | --- |
| resources | 按收集到的 resource_id 列表逐条 | 只清会话实际用到的 |
| interviews | `where(session_id=...)` | 面试挂在会话上 |
| chat_messages | `where(session_id=...)` | 同上 |
| sessions | 主键删 | 最后删轴 |
| MinIO 对象 | commit 之后按 storage_path 删 | 删库后删文件，失败只记日志 |

## 常见误区

- **误区：删会话只删 sessions 表那一行。** 消息、面试、资源都成了孤儿数据。
- **误区：把「删除会话」写成一个事务里连对象存储也删。** 对象存储调用不在数据库事务里，删文件失败也回滚不了数据库。
- **误区：先删资源行再删消息。** 顺序无所谓，但要在同一事务里；遇到外键约束时依赖顺序更关键。
- **误区：不改前端缓存。** 删除成功后本地还留着旧消息数组，再打开会话会显示已删数据。

## 自测（带答案）

1. 删会话要删哪几张表的数据？—— interviews、chat_messages、resources（按收集到的 id）、sessions。
2. resource_id 从哪来？—— 该会话所有消息的 request_segments / response_segments JSON 里。
3. 对象存储删除失败怎么办？—— 只记 warning，不回滚数据库；保留巡检兜底。
4. 删除接口返回什么统计？—— deleted_messages / deleted_interviews / deleted_resources。
5. 为什么查询会话要先加 `user_id` 条件？—— 防止越权；别人的会话一律 404。

## 面试题

**Q：删除会话涉及多张表和外部存储，如何设计？**
A：数据库内的级联删除放在同一事务里保证原子性；外部对象存储无法参与事务，所以放在 commit 之后做「尽力而为」的清理，失败只记录日志，由对账/巡检任务兜底。返回值给出删除计数，便于确认影响范围。
