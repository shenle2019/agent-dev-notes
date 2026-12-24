# 面试表：把一场面试的问答单独存

## 一句话说清

一场面试 = **一条入口消息 + 一张 `interviews` 记录**；完整问答以 JSON 数组存在 `qa_object` 里，`message_id` 加唯一约束，保证一条消息只对应一场面试。

## 要解决的问题

1. 一场模拟面试可能有二三十轮问答，都塞进聊天记录里吗？
2. 面试有「进行中 / 已结束 / 异常」三种状态，放哪？
3. 面试时长（分钟）怎么记录？
4. 聊天里那张「查看面试记录」的卡片，点开要拿到什么？
5. 一个人在同一会话里能做几场面试？会不会串？

## 知识地图

- `interviews` 表：id / user_id / session_id / message_id（唯一）
- 载荷字段：`qa_object`（JSON 数组）、`interview_duration`、`status`
- 访问入口：`GET /interviews/{interview_id}` → `InterviewDetailResponse`
- 隔离规则：所有查询都带 `user_id = current_user.id`

## 表字段

| 字段 | 说明 |
| --- | --- |
| id | 主键 |
| user_id | 归属用户（索引） |
| session_id | 所属会话（索引） |
| message_id | 面试入口消息 ID，**唯一** |
| qa_object | JSON：`[{"id":..., "question":..., "answer":..., "created_at":...}]` |
| interview_duration | 面试时长（秒），默认 0 |
| status | 0 进行中 / 1 已结束 / 2 异常（索引） |
| created_at / updated_at | 创建与最后更新时间（updated_at 自动更新） |

索引：

```python
Index("idx_session_id_message_id", "session_id", "message_id")
```

## 为什么是 JSON 数组而不是「面试问答明细表」

| 方案 | 查询 | 写入 | 改动成本 |
| --- | --- | --- | --- |
| 明细表 `interview_qa` | 可按题分页、按题统计 | 每题一行 | 表多一张、join 多一次 |
| `qa_object` JSON | 整场一次读出 | 整场一次写 | 结构变更只改 JSON |

面试问答的典型用法是**整场读出来展示**，很少按单题查询，所以 JSON 更省事。代价：

- 不能对「某一题」做 SQL 级查询/索引（想按题搜索就得另建表）。
- 修改其中一题要读出整个 JSON、改完写回（整字段替换）。
- JSON 字段大时别随便 `SELECT *`。

## 入口消息与状态

- 聊天里那条消息 `status = 1`，`interview_id` 指向本表主键。
- `message_id` 加 `unique=True`：一条消息只能有一场面试，防止重复生成卡片。
- 列表里展示 `interview_duration`（分钟 = 秒 / 60）；状态决定显示「进行中 / 已结束 / 异常」。

## 接口：一个查询

```python
@router.get("/{interview_id}")
def get_interview_detail(
    interview_id: Annotated[int, Path(gt=0)],
    db: DBSession,
    current_user: CurrentUser,
) -> StandardResponse:
    interview = SessionService.get_interview_detail(
        db=db, user_id=current_user.id, interview_id=interview_id
    )
    data = InterviewDetailResponse(
        id=interview.id, session_id=interview.session_id,
        message_id=interview.message_id, qa_object=interview.qa_object,
        interview_duration=interview.interview_duration, status=interview.status,
        created_at=interview.created_at, updated_at=interview.updated_at,
    )
    return StandardResponse(code=0, message="面试详情获取成功", data=data)
```

- 路径参数 `Path(gt=0)`：id 必须正数，防非法值。
- 查询条件必须同时有 `id` 和 `user_id`：拿到别人的 interview_id 也查不到，返回 404「面试记录不存在」。
- 响应字段与前端 `InterviewDetail` 类型一一对应（见「前后端联调」一篇）。

## 流程与对比

```
用户点「开始模拟面试」
 → 聊天里插入一条 status=1 的助手消息（占位）
 → 流式问答进行中，interviews.status=0
 → 问答结束，写 qa_object、interview_duration，status=1
 → 前端聊天里显示卡片；点击 → GET /interviews/{id} → 弹窗展示
```

## 常见误区

- **误区：把 `message_id` 当普通外键，不加唯一约束。** 并发或重试时可能出现两条面试记录挂在同一消息上。
- **误区：面试详情接口只按 interview_id 查。** 必须带 `user_id`，否则越权。
- **误区：qa_object 里存了上游模型返回的原始结构。** 要收敛成稳定的字段（question / answer 等），否则前端渲染会被模型格式变化打穿。
- **误区：`updated_at` 忘了自动更新。** 只写 `default` 而不写 `onupdate`，改完状态时间不变。

## 自测（带答案）

1. interviews 表中 `message_id` 为什么加唯一约束？—— 一条入口消息只能对应一场面试，防止重复卡片。
2. `qa_object` 存在一张独立明细表里可以吗？—— 可以，但若只需整场读，JSON 更简单；需要按题查询时再拆表。
3. 面试详情接口如何防止越权？—— 查询条件加 `user_id = current_user.id`，查不到统一 404。
4. `status` 的三个值分别是什么？—— 0 进行中 / 1 已结束 / 2 异常。
5. 面试时长单位是什么？—— 秒；展示时再换算为分钟。

## 面试题

**Q：为什么把面试问答存 JSON，而不是再建一张「问答表」？**
A：看访问模式：面试记录总是整场读、整场写，JSON 一次往返就够；建明细表多一张表、多一次 join，只有在需要按题检索/统计时才划算。

**Q：如何处理「一条消息只能有一场面试」的并发问题？**
A：数据库层对 `message_id` 建唯一索引，靠约束兜底；应用层在创建前先查是否已有面试记录，冲突时返回已有记录而不是新插一条。
