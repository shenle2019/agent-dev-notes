# 资源表：文件元数据的统一账本

## 一句话说清

所有上传文件的**元数据**集中在 `resources` 一张表：它知道文件叫什么、存哪、属于谁、什么时候过期；文件本体放对象存储，业务表只引用 `resource_id`。

## 要解决的问题

1. 用户上传的简历、学习资料、头像、聊天里的 PDF 图片，分散在不同业务表里吗？
2. 同一个文件重复上传，怎么不重复占对象存储？
3. 有的文件要留 30 天，有的 2 小时就过期，怎么区分？
4. 用户删了会话，它上传过的文件谁来清理？
5. 怎么快速找到「某个用户在某个分类下的文件」？

## 知识地图

- `resources` 表：resource_type / storage_scene / upload_purpose / doc_category / file_hash / storage_path / user_id / expire_time / create_time
- 去重键：`uk_file_hash_user_id (file_hash, user_id)`
- 辅助索引：`idx_user_id_doc_category (user_id, doc_category)`
- 三类「场景」：长过期 / 短过期 / 只提取不存原件 / 永久
- 文件本体：对象存储（MinIO）

## 表结构

| 字段 | 说明 |
| --- | --- |
| id | BigInteger 主键 |
| resource_type | 0 文件 / 1 图片 / 2 音频 |
| storage_scene | 0 长过期 / 1 短过期 / 2 只提取不存原件 / 3 永久 |
| upload_purpose | 0 普通资源 / 1 用户头像 |
| file_name | 原始文件名 |
| file_hash | 内容 MD5（String(64)） |
| storage_path | 对象路径 `minio://bucket/key` |
| doc_category | 简历 / 学习资料 / 通用（String(32)） |
| user_id | 归属用户，外键 |
| expire_time | 过期时间，可空（永久为 NULL） |
| create_time | 创建时间（数据库默认 now） |

```python
UniqueConstraint("file_hash", "user_id", name="uk_file_hash_user_id")
Index("idx_user_id_doc_category", "user_id", "doc_category")
```

## 三个关键设计

### 1. 去重按「用户 + 内容哈希」

- 哈希用 **MD5**：内容一样 → 哈希一样。算法选择不是因为安全，而是够快、够短。
- 唯一键带 `user_id`：**不能按文件名去重**（同名内容可能不同），也**不能跨用户去重**（A 传过不等于 B 能直接拿到人家的文件路径）。
- 命中唯一键 → 直接返回旧资源，`is_deduplicated = true`，不再上传一次对象。

### 2. 场景决定过期时间

| storage_scene | 含义 | expire_time |
| --- | --- | --- |
| 0 | 长过期 | now + 30 天 |
| 1 | 短过期 | now + 2 小时 |
| 2 | 只提取不存原件 | now + 2 小时（且不上传对象） |
| 3 | 永久 | NULL |

- 过期时间是**绝对时间**，由上传时算好写进表；清理脚本只看 `expire_time < NOW()`。
- 永久用 NULL 表示，清理条件写 `expire_time IS NOT NULL AND expire_time < NOW()`，别让 NULL 被比较运算符坑。

### 3. 头像的特殊路径

只有 `upload_purpose = 1` 的图片才允许更新 `users.avatar`；普通图片上传不会碰用户表。

## storage_path 的约定

```
minio://<bucket>/user_<user_id>/<folder>/<md5><ext>
```

- 带 `minio://` 前缀 → 清理时只处理这个前缀的路径，本地路径不会误删。
- 对象键放用户 id + 哈希，天然不冲突，也方便定位。
- 同一对象被多条资源引用时（比如同用户同文件再次上传命中同一行）只删一次。

## 流程

```
上传 → 校验（扩展名/MIME/大小）→ 计算 MD5
   → 查 (file_hash, user_id) 是否已存在 → 存在：返回旧资源，is_deduplicated=true
   → 不存在：按场景算过期时间 → scene=2 只建档不传对象；否则传对象存储
   → 写 resources 一行 → 返回 resource_id
```

## 常见误区

- **误区：用文件名做去重。** 同名不同内容会被误判为重复；不同名同内容又会重复存储。要用**内容哈希**。
- **误区：去重不区分用户。** 会导致用户 B 引用到用户 A 的对象路径，越权且清理由此混乱。
- **误区：`storage_scene` 不校验，随便传数字。** 越界的场景值要直接报错，否则过期时间算不出来。
- **误区：`expire_time` 默认写当前时间。** 永久资源要为 NULL；默认值写错会让所有永久文件都被清理。

## 自测（带答案）

1. 去重唯一键是哪两列？为什么是这两列？—— `(file_hash, user_id)`：内容相同且同一用户才叫重复。
2. `storage_scene = 2` 的特别之处？—— 只提取文本、不存原件，所以不往 MinIO 传对象，只有元数据。
3. `expire_time = NULL` 代表什么？—— 永久有效，清理脚本要显式排除。
4. `storage_path` 为什么加 `minio://` 前缀？—— 清理逻辑据此区分对象存储路径与其他路径，避免误删。
5. `doc_category` 的索引为什么和 `user_id` 一起建？—— 典型查询是「某用户某分类下的文件」，等值列放前面。

## 面试题

**Q：资源统一表的好处是什么？如果不用它，会怎样？**
A：好处是「文件」这件事只有一套账本：去重、过期、清理、归属都在一处。不用它，每个业务各存各的文件字段，重复上传无法识别，删业务后留下孤儿对象，过期清理也无从下手。

**Q：为什么用数据库唯一约束而不是只靠应用层查重？**
A：并发上传同一文件时，两个请求可能同时「查不到」然后都去插入；唯一约束让数据库兜底，第二个插入失败并转成「已存在」返回，不会出现两行同哈希资源。
