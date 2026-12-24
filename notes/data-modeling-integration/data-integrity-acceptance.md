# 文件数据完整性验收：接口、数据库、对象存储三层对上

## 一句话说清

验收一个文件功能，不是看上传接口返回了什么，而是**三层都查**：接口回显的数据、数据库 `resources` 表里的记录、MinIO 里的对象——三者描述的是同一个文件。

## 要解决的问题

1. 上传成功了，怎么证明数据是对的？
2. 同一个文件传两次，怎么验证去重生效了？
3. 「只提取不存原件」的文件，怎么验证它确实没占用对象存储？
4. 头像上传到底改了哪张表的哪个字段？
5. 过期的文件被清理后，怎么确认对象和记录都没了？

## 知识地图

- 第一层：接口回显（接口返回的 resource_id、is_deduplicated、expire_time 等）
- 第二层：数据库 `resources` 行（与实际参数一致）
- 第三层：对象存储对象（`minio://bucket/key` 存在）
- 五个校验点：上传成功 / 去重 / 场景策略 / 头像策略 / 过期清理
- 汇总成一张可重复跑的验收清单

## 五个校验点

### ① 上传成功

- 接口返回 `code = 0`，data 含 `resource_id`、`file_path`、`file_hash`、`resource_type`、`storage_scene`、`expire_time`、`is_deduplicated`。
- `resources` 表存在这一行，`storage_path` 以 `minio://` 开头，`user_id` 是当前用户。
- 用 MinIO 客户端 `stat_object` 或下载回来，对象存在且字节数一致。

| 检查 | 期望 |
| --- | --- |
| resource_id | > 0 |
| is_deduplicated | false（第一次） |
| expire_time | 按 scene 算出（或 NULL） |
| 对象存在 | 是 |

### ② 同用户同文件去重

- 再传一次相同内容 → `is_deduplicated = true`，`resource_id` 与第一次**相同**。
- 数据库中仍然只有一行（唯一键 `(file_hash, user_id)`）。
- 对象存储仍然只有一个对象。

### ③ 场景策略

| scene | expire_time | 对象是否上传 |
| --- | --- | --- |
| 0 | now + 30d | 是 |
| 1 | now + 2h | 是 |
| 2 | now + 2h | **否**（只存档不传） |
| 3 | NULL | 是 |

- scene=2 的文件查 `resources` 有行，但对象存储里没有对象；它的内容可能已被提取成文本放在别处（如 `file_extracted_text`）。

### ④ 头像策略

- `upload_purpose = 1` 的图片上传后，`users.avatar` 被更新为该资源路径；**其它用途的图片不应改 `users` 表**。

### ⑤ 过期清理

- 把 `expire_time` 改成过去 → 跑 `scripts/run_expired_resource_cleanup.py --once` → 再查：`resources` 那行没了，MinIO 那个对象也没了（`stat_object` 报不存在）。
- 触发清理的判定：`expire_time < now` 且 `expire_time IS NOT NULL`。

## 怎么验：三层各用什么

```bash
# 第一层：接口（curl / Swagger / 前端）
curl -X POST http://127.0.0.1:8000/upload/file -H "Authorization: Bearer ..." -F file=@demo.pdf -F storage_scene=0
# 第二层：数据库
SELECT id, file_hash, storage_scene, expire_time, storage_path, user_id FROM resources WHERE id = 1;
# 第三层：对象存储（MinIO 控制台或客户端）
mc stat local/agent-resources/user_1/.../md5.pdf
```

## 流程与对比

```
正常上传链路：接口 → service → MySQL 写元数据 → MinIO 存对象 → 接口回显
验收链路：    接口 → 比对 MySQL → 比对 MinIO
             ↑ 三层任意一处对不上，就是 bug
```

| 常见 bug | 在哪一层能发现 |
| --- | --- |
| 返回的 resource_id 是 0 | 接口层 |
| expire_time 算错 8 小时 | 数据库层（对比 now） |
| 对象没传上去 | 对象存储层 |
| 去重没生效，库里两行 | 数据库层 |
| 删了记录没删对象 | 清理后查对象存储 |

## 常见误区

- **误区：只看接口返回的 JSON。** 返回体可能是拼的；必须落到表里、对象里核对。
- **误区：只看数据库。** 对象存储里可能根本没有那个对象。
- **误区：验收只测「正常上传」。** 去重、场景、头像、过期清理四个分支才是 bug 高发区。
- **误区：拿 2 小时过期场景测 30 天逻辑。** 场景选错，期望值全错。

## 自测（带答案）

1. 三层一致指的是哪三层？—— 接口回显、数据库记录、对象存储对象。
2. 怎么验证去重生效？—— 同用户再传相同文件：`is_deduplicated` 为 true、`resource_id` 不变、库中一行、对象一份。
3. scene=2 的文件对象存储里有对象吗？—— 没有；只存入元数据，不存原件。
4. 头像上传的唯一入口条件？—— `upload_purpose = 1` 的图片。
5. 怎么验证过期清理？—— 把 expire_time 改为过期 → 跑清理脚本 → 查 `resources` 无该行、MinIO 无该对象。

## 面试题

**Q：如果你只能选一个测试手段来验收文件功能，选什么？**
A：三层核对。只看接口会漏掉「返回成功但没落库/没传对象」；直接查库和对象存储，再对比接口回显，才是端到端证据。

**Q：怎么设计文件上传的测试用例集合？**
A：围绕参数组合来：合法/非法（后缀、MIME、大小）、去重（同用户/跨用户）、场景（0/1/2/3 的 expire_time 与是否上传对象）、用途（头像/普通）、过期清理（过期/未过期/永久）。再补并发（同文件同时传两次）与越权（无权查看别人的 resource）。
