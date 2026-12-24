# 聊天记录分页接口：倒序分页，单页反转

## 一句话说清

按 `created_at DESC, id DESC` 取一页，**取完把这一页反转成升序**再返回——既保证「拿到最新的 N 条」，又保证前端渲染时页内顺序是从旧到新。

## 要解决的问题

1. 聊天记录怎么分页？正序还是倒序？
2. 一页 20 条，第 1 页是最新的还是最早的？
3. 同一条消息里的问答两栏（request/response）怎么返回？
4. 引用来源（知识库片段）里的 chunk 被删了怎么办？
5. 用户拿着别人的 session_id 来查，怎么挡？

## 知识地图

- 路由：`GET /sessions/{session_id}/messages`
- 参数：`session_model`、`page`（≥1）、`page_size`（1–100，默认 20）
- 权限：先校验会话归属（`user_id`）→ 不存在统一 404
- 计数：`count` 得 `total`，`has_more = page * page_size < total`
- 排序：`created_at DESC, id DESC` 取页，返回前 `reverse()`

## 路由与参数

```python
@router.get("/{session_id}/messages", response_model=StandardResponse,
            response_model_exclude_none=True, summary="获取会话消息列表")
def get_session_messages(
    session_id: Annotated[int, Path(gt=0)],
    db: DBSession,
    current_user: CurrentUser,
    session_model: Annotated[int, Query(ge=0, le=2, description="0学习/1面试/2笔记")] = 0,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
):
```

- `response_model_exclude_none=True`：空字段不下发（如普通消息没有 `interview_id`），响应更干净。
- 非法的 `page` / `page_size` 由 FastAPI 的 Query 约束挡在 422。

## 核心查询

```python
def get_session_messages(db, user_id, session_id, page, page_size, session_model=None):
    _ensure_session_belongs_to_user(db, user_id, session_id, session_model)
    total = db.scalar(select(func.count()).select_from(ChatMessage).where(ChatMessage.session_id == session_id))
    rows = db.scalars(
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc())
        .offset((page - 1) * page_size).limit(page_size)
    ).all()
    rows.reverse()             # ← 单页翻回升序
    has_more = page * page_size < total
    ...
```

| 步骤 | 目的 |
| --- | --- |
| 校验归属 | 防止越权（别人会话查不到） |
| 先 count | 算 `has_more` |
| DESC 取页 | 第 1 页拿到最新的一批 |
| `rows.reverse()` | 页内升序，前端从上往下读是「先旧后新」 |
| 返回 `has_more` | 前端据此决定是否停止加载 |

## 返回的每条消息

`ChatMessageItem` 字段：`id`、`request_id`、`status`、`interview_id`、`request_text`、`response_text`、`request_segments`、`response_segments`、`response_payload`、`sources`、`created_at`。

- `_build_segments`：只保留 `type ∈ {file, image, audio}` 的片段。
- `_build_reference_sources`：按 raw 里的 `chunk_id` 查 `KnowledgeChunk` 并 join `Resource.file_name`，补齐 `file_name / chunk_index / text`。
- **chunk 已被删**（关联不到）：返回一条标记 `{"chunk_id", "score", "file_name": "", "chunk_index": None, "text": "该参考片段已被删除"}`，不让整个接口报错。

## has_more 的边界

- `has_more = page * page_size < total`。
- 第 1 页 20 条、total 20 → false，前端不再请求。
- 第 1 页 20 条、total 45 → true；第 3 页取完 5 条 → `60 < 45` 为 false。

## 流程与对比

| 方案 | 第 1 页拿到 | 前端处理 |
| --- | --- | --- |
| 正序分页 ASC | 最早的 20 条 | 想看最新还要点到最后 |
| 倒序分页 DESC，页内不反转 | 最新 20 条，但倒着排 | 先把页内反转一遍 |
| **倒序取页 + 单页反转** | 最新 20 条，且旧→新 | 按顺序渲染，向上加载更旧 |

## 常见误区

- **误区：只按 `created_at` 排序。** 同一秒插入的多条会顺序不稳，要加 `id` 作第二排序键。
- **误区：分页取完忘了反转。** 前端会看到「先回复、后提问」。
- **误区：`sources` 直接读 raw 里的 chunk_id 返回。** 原始片段可能被删；要容错，不能因为一条坏引用让整页 500。
- **误区：不校验 session 归属，只按 session_id 查。**

## 自测（带答案）

1. 第 1 页返回的是最新的还是最早的消息？—— 最新的 20 条，页内升序。
2. `rows.reverse()` 解决什么问题？—— 倒序分页取到大页码里较新的一批，反转为升序方便前端从上到下渲染。
3. `has_more` 怎么算？直接 `total > page_size` 行吗？—— 不行，要 `page * page_size < total`；第 3 页是否还有要看 60 与 total。
4. 引用的 chunk 被删会怎样？—— 返回占位文本「该参考片段已被删除」，不抛异常。
5. 为什么排序要带 id？—— created_at 相同（同秒）时保证稳定顺序，避免翻页重复/漏条。

## 面试题

**Q：用 OFFSET 分页，数据量很大时会有什么问题？如何优化？**
A：OFFSET 大会导致数据库要扫描并丢弃前面的行。可改为游标分页（以 `created_at, id` 为游标，查「比游标更早的」）；聊天记录天然适合游标。

**Q：为什么接口要 `response_model_exclude_none=True`？**
A：可选字段（如 `interview_id`）为空时不输出，减少响应体积，前端也不用为 null 写额外判断。
