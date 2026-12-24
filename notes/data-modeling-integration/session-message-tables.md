# 会话表与消息表：两层结构撑起聊天记录

## 一句话说清

**会话表管「这是哪一场对话」，消息表管「这场对话里说过什么」**——两层分开，列表页只查会话表，进入对话才按 `session_id` 分页查消息。

## 要解决的问题

1. 左侧历史列表要展示几十个标题，难道每次都要把全部消息拉出来？
2. 一条消息既有文字，又有图片、文件、语音，字段怎么设计？
3. 同样是聊天记录，学习、面试、笔记三种场景混在一张表里怎么区分？
4. 记录多了之后，查询从哪里慢起？
5. 「面试转写入口」这一条特殊消息，怎么和普通消息区分？

## 知识地图

- `sessions`：id / user_id / session_model / title / created_at
- `chat_messages`：一次问答一行（request_text + response_text）
- 分支字段：`status`、`interview_id`
- 大字段：`request_segments`、`response_segments`（JSON）
- 索引：`idx_session_id_created_at (session_id, created_at)`

## 会话表 sessions

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | BigInteger 主键 | |
| user_id | FK users.id，索引 | 数据按用户隔离 |
| session_model | int | 0 学习 / 1 面试 / 2 笔记 |
| title | String(255) | 列表展示的标题 |
| created_at | BigInteger | Unix 秒 |

要点：

- **列表页只查这张表**。`SELECT ... WHERE user_id=? AND session_model=? ORDER BY created_at DESC, id DESC LIMIT ...`，不 join 消息表。
- `session_model` 是过滤条件，也是「场景」的载体；同一用户在不同模式下看到各自的会话列表。
- 排序时 `created_at` 可能相同（同一秒创建两条），所以补一个 `id DESC` 保证稳定。

## 消息表 chat_messages

| 字段 | 说明 |
| --- | --- |
| id | 主键 |
| user_id | 归属用户 |
| session_id | 外键指向 sessions.id |
| select_model | 0 默认 / 1 知识精讲 / 2 刷题 / 3 简历优化 / 4 模拟面试 / 5 面试复盘 |
| request_id | 一次请求的编号（String(64)，索引） |
| request_text / response_text | MEDIUMTEXT，用户说的与助手答的 |
| request_segments / response_segments | JSON，多模态分段（文件/图片/音频） |
| response_payload | JSON，结构化响应（如测试题、学习工作流） |
| reference_sources | JSON，知识库引用片段 |
| status | 0 常规 / 1 面试转写入口 |
| interview_id | 可空，指向 interviews.id，索引 |
| file_extracted_text | MEDIUMTEXT，从文件里提取的文本 |
| created_at | BigInteger，Unix 秒 |

索引：

```python
Index("idx_session_id_created_at", "session_id", "created_at")
```

### 为什么一行存一问一答

- 消息天然成对：用户问 → 助手答。一行两个字段，查询一次拿到整轮对话。
- 流式输出完成后，把完整文本写回 `response_text`；中途出错由 `status` 或 `response_payload` 表达。
- 如果一行只存一个角色，分页边界很容易把一对问答切开；成对存储后，一页就是若干完整的轮次。

### 为什么大文本用 MEDIUMTEXT

- 普通 `VARCHAR(255)` 放不下长回答；`TEXT` 上限 64KB 对长文转写也可能不够；`MEDIUMTEXT`（16MB）是折中。
- 大字段不要频繁 `SELECT *`。列表查询只取需要的列；正文在大字段里，按需再取。

## 两种「特殊消息」

1. **面试转写入口**：`status = 1` 且带 `interview_id`。它在聊天记录里只显示一张卡片（如「模拟面试 · 12 分钟」），点开后再调 `/interviews/{id}` 拿完整问答。
2. **带附件的消息**：`*_segments` JSON 数组里每一项形如 `{"type":"file","name":"简历.pdf","url":"...","resource_id":3}`。

这样普通列表查询的 SQL 不用变——特殊内容只是某几个字段有值。

## 流程与对比

| 查询 | 走哪张表 | 条件 |
| --- | --- | --- |
| 侧栏会话列表 | sessions | `user_id + session_model`，按创建时间倒序分页 |
| 进入某个对话 | chat_messages | `session_id`（并校验归属 `user_id`），按创建时间分页 |
| 查面试详情 | interviews | `interview_id`（并校验 `user_id`） |

## 常见误区

- **误区：消息表只需要 `content` 一个字串。** 那样文件、引用、结构化载荷都只能塞进字符串里再解析，查询和渲染都会很痛。
- **误区：只在 `session_id` 上建索引就够了。** 常见查询是 `WHERE session_id=? ORDER BY created_at DESC`——所以复合索引是 `(session_id, created_at)`。
- **误区：`created_at` 用默认值也行，反正都是「现在」。** 一页里同一秒插入的多条记录必须有第二排序键（id），否则翻页会重复或漏条。
- **误区：一个用户删了会话，消息还留在表里。** 要么外键级联，要么在 service 层显式按 `session_id` 删除；后者还能顺便统计删了多少条。

## 自测（带答案）

1. 会话列表页需要查 chat_messages 吗？—— 不需要；标题、时间都在 sessions 表里。
2. 复合索引为什么是 `(session_id, created_at)` 而不是 `(created_at, session_id)`？—— 查询条件是先按 `session_id` 过滤，再按时间排序；把等值过滤列放前面。
3. `request_segments` 里存什么？—— 这一段请求里的多模态片段（文件、图片、音频），每项带 type/name/url/resource_id。
4. `status=1` 的消息代表什么？—— 面试转写入口，一条普通聊天里挂着的「面试记录」卡片。
5. 一行存一问一答，前端要做什么适配？—— 把一行记录拆成 user 与 assistant 两条 `UiMessage`（`flatMap`）。

## 面试题

**Q：聊天记录表你会怎么设计索引？**
A：主查询是「某会话按时间倒序翻页」，建 `(session_id, created_at)` 复合索引；再按 `user_id`、`request_id` 等查询需求单独建单列索引。若有「按用户查所有消息」的需求，可加 `(user_id, created_at)`。

**Q：一条消息里带了三张图，你会怎么存？**
A：消息正文里存文本，占位标记或分段 JSON 里存 `resource_id` 与顺序；图片文件本身在对象存储，`resources` 表留元数据。不要建「消息图片」单独一张表，除非需要按图片反查消息。

**Q：为什么不用 NoSQL 存聊天记录？**
A：关系型有现成的强一致、外键、事务、复杂查询；聊天记录量级并不极端，分页查询用索引就能稳。NoSQL 的优势在超大写入吞吐和灵活 schema，这里不是刚需。若真要用，也要想清楚删除级联和统计怎么做。
