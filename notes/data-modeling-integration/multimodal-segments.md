# 多模态消息分段：文字之外的文件、图片与音频

## 一句话说清

一条消息除了文字，还可能带着文件、图片、音频——后端用 `request_segments` / `response_segments` 两个 **JSON 字段**存这些片段，每段形如 `{type, name, url, resource_id}`；前端按 `type` 动态渲染不同组件。

## 要解决的问题

1. 用户发消息时附了一张图、一个 PDF、一段录音，怎么存？
2. 这些附件是该存进 `content` 字符串里，还是另外建表？
3. 前端怎么知道这条消息里有哪些非文字的内容？
4. 附件对应的实体文件在哪、怎么关联回 `resources` 表？
5. 后端返回的 JSON 里片段太多、类型不认识怎么办？

## 知识地图

- 字段：`request_segments`（用户侧）、`response_segments`（助手侧）——都是 JSON
- 片段类型：`SegmentType = 'file' | 'image' | 'audio'`
- 片段结构：`type`、`name?`、`url?`、`resource_id?`
- 实体：`resource_id` → `resources.id`（文件本体在对象存储）
- 过滤：`_build_segments` 只保留三种合法 type

## 片段 JSON 长什么样

```json
[
  { "type": "image", "name": "screenshot.png", "url": "https://.../screenshot.png", "resource_id": 31 },
  { "type": "file",  "name": "resume.pdf",    "url": "https://.../resume.pdf",    "resource_id": 32 }
]
```

| 字段 | 说明 |
| --- | --- |
| type | file / image / audio |
| name | 原始文件名（展示用） |
| url | 访问地址（可以是签名 URL 或代理 URL） |
| resource_id | 对应 `resources.id`，用于权限、清理、追溯 |

## 为什么用 JSON 而不是独立表

| 方案 | 读取 | 灵活性 | 缺点 |
| --- | --- | --- | --- |
| JSON 字段 | 和消息一起读出，前端直接渲染 | 新增片段类型只改结构 | 不能按片段查 SQL |
| 独立 `message_segments` 表 | 需要 join | 可查询、可索引 | 多一次 join，写入要拆两处 |

本项目里片段**永远跟着消息一起读**，不会单独查「所有带图片的消息」，所以 JSON 足够。如果将来要做「按资源反查消息」之类需求，再建关联表也不迟。

## 写入与读取

- 写入：发送消息时 `request_segments` 随消息一起落库；附件必须先上传，拿到 `resource_id` 再拼片段。
- 读取：`_build_segments(raw)` 把数据库里的原始 JSON 过滤成只含 `type ∈ {file, image, audio}` 的列表。
- 丢失 `resource_id` 的片段仍可显示（有 url 就行），但清理会话时会找不到它对应的资源，所以**上传和带片段必须成对**。

## 渲染

```vue
<template v-for="(seg, i) in message.segments" :key="i">
  <img v-if="seg.type === 'image'" :src="seg.url" :alt="seg.name" />
  <audio v-else-if="seg.type === 'audio'" :src="seg.url" controls />
  <a v-else-if="seg.type === 'file'" :href="seg.url" target="_blank">{{ seg.name }}</a>
</template>
```

- 按 `type` 分支，未知类型忽略（不要报错）。
- 图片可以点开放大；音频用 `<audio controls>`；文件用链接下载。
- 一条消息的 `segments` 为空数组时就是普通文字气泡。

## 与其它字段的关系

- `status = 1` + `interview_id`：面试转写入口消息——不是片段而是另一套卡片。
- `reference_sources`：引用来源（`[{chunk_id, score, file_name, ...}]`），和 segments 不同，是「答据」而不是附件。
- `response_payload`：结构化响应（比如一组题），也是 JSON。

## 常见误区

- **误区：把 image 的 base64 直接塞进 JSON。** JSON 会变大、数据库存二进制不合适；应该传对象存储再存 URL。
- **误区：`url` 是长期有效地址，`resource_id` 不重要。** 清理/权限/追溯都靠 resource_id；没有它，会话删除时那份文件就永远清不掉。
- **误区：认为 segments 只能是用户发的。** 助手也能回图片/文件（`response_segments`）。
- **误区：片段 type 不认识就报错。** 过滤掉未知 type 更稳，兼容未来扩展。

## 自测（带答案）

1. 附件存在哪两个字段里？—— `request_segments`、`response_segments`（JSON）。
2. 一个片段有哪四个可能的字段？—— type、name、url、resource_id。
3. 为什么片段里要带 resource_id？—— 关联 `resources` 表，用于权限、追溯和删会话时清理。
4. 后端读片段时为什么要过滤 type？—— 只保留 file/image/audio 三种；未知类型可能是脏数据，过滤掉更稳。
5. 一条消息带了三张图，segments 有几个元素？—— 三个，各带自己的 type/url/resource_id。

## 面试题

**Q：多模态消息你会选择 JSON 字段还是独立关联表？各有什么取舍？**
A：JSON：读写一次完成、结构灵活，适合「整体读、整体写」；缺点是不能 SQL 索引片段、不能按片段查。独立表：可查询可索引、便于统计，但要 join、写入要拆。本项目选 JSON 是因为访问模式是整体读取。
