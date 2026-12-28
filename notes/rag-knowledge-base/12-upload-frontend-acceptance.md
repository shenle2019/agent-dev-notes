# 上传接口与前端：一次成功的上传长什么样

## 一句话说清

前端 `uploadDocument(file, docCategory)` 把文件与 `doc_category` 用 FormData 发到 `POST /upload/file`；后端存文件、写 resources、同步走 RAG 入库，返回 `resource_id` 等字段——「上传成功」不等于「入库成功」，验收要把 Qdrant 和 MySQL 都看一眼。

## 要解决的问题

1. 前端上传接口怎么调，传哪些参数？
2. 后端 `/upload/file` 的入参与返回有哪些字段？
3. 上传成功后，怎么验证真的入库了？
4. 重复上传同一文件会怎样？
5. 验收时最容易漏什么？

## 知识地图

```
前端 Upload（组件在 ChatInput.vue）
   │  uploadDocument(file, docCategory)
   │  FormData: file, upload_purpose=0, storage_scene=0, doc_category
   ▼
POST /upload/file   (multipart/form-data)
   │  UploadService.save_file → (resource, is_deduplicated)
   │  if resource.resource_type == RESOURCE_TYPE_FILE:
   │        file.file.seek(0)
   │        RagService.ingest_from_bytes(..., resource_id=resource.id, ...)
   ▼
返回 { message, resource_id, file_path, file_hash, resource_type,
       storage_scene, upload_purpose, doc_category, expire_time,
       is_deduplicated, avatar_url }
```

## 核心概念

| 字段 | 说明 |
| --- | --- |
| `doc_category` | 前端三选一：`resume` / `study_material` / `general` |
| `upload_purpose` | 0 = 文档用途；1 = 头像 |
| `storage_scene` | 0 = 文档场景；3 = 头像场景 |
| `is_deduplicated` | 是否命中了 `file_hash + user_id` 的重复文件 |
| `resource_id` | 后续操作要用的资源 ID |
| `resource_type` | 0 文件、1 图片、2 音频（只有文件才走 RAG） |

## 流程与对比

**验收清单（上传后逐条打勾）**

| # | 检查项 | 怎么验 |
| --- | --- | --- |
| 1 | PDF / DOCX / TXT 都能上传 | 各传一份，看 201 |
| 2 | 支持的格式限制 | 传 .exe 之类应被拒 |
| 3 | 必须分类 | 选 resume / study_material / general 各传一份，`doc_category` 回显正确 |
| 4 | 资源行 | `resources` 有 row，`file_hash`、`user_id` 对 |
| 5 | 切块行 | `knowledge_chunks` 有该 resource 的块，chunk_index 从 0 递增 |
| 6 | 向量点 | Qdrant 里能按 payload 的 `user_id + file_name` 搜到点，点数 = 块数 |
| 7 | 对得上 | 每个块的 `vector_id` 在 Qdrant 中存在（一一对应） |
| 8 | 去重 | 同用户同文件再传 → `is_deduplicated=true` |
| 9 | 隔离 | A 用户检索不应看到 B 用户的块 |
| 10 | 检索冒烟 | 用文档里的原句当问题搜，score 明显高于 0.4 |

**重复上传的行为**：资源层按 `file_hash + user_id` 唯一判重（`is_deduplicated`）；RAG 层无论是否去重，只要是文件类型都会再走一遍 `ingest_from_bytes`（先删旧向量、再写新块）。

## 常见误区

- **只看接口 200 就当成功**：要确认 Qdrant 与 MySQL 都写进去了。
- **忘了 `file.file.seek(0)`**：文件指针已被存储层读过，不回到开头再读就是空。
- **头像上传复用文档接口**：用 `upload_purpose=1` + `storage_scene=3`，不进 RAG。
- **以为上传接口是异步**：代码是同步 `ingest_from_bytes`，大文件会很慢。
- **忽略 `is_deduplicated`**：以为重复上传一定写了新向量。

## 自测（带答案）

1. 前端上传文档的 FormData 里有哪几个字段？
   答：`file`、`upload_purpose=0`、`storage_scene=0`、`doc_category`。
2. 上传成功后哪两处能证明入库成功？
   答：MySQL `knowledge_chunks` 有新块；Qdrant 按 `user_id + file_name` 能过滤到对应的点，且数量一致。
3. 同一文件重复上传，前后端分别有什么体现？
   答：`is_deduplicated=true`；RAG 侧仍会重新 ingest（先删旧向量再写）。
4. 为什么只有文件的 `resource_type` 才走入库？
   答：图片/音频不切块不 embedding，不入知识库。

## 面试题

1. **设计一个文件上传接口需要返回什么？**
   答：`resource_id`、存储路径、`file_hash`、类型、分类、去重标记、过期时间等；前端凭 resource_id 继续后续操作。
2. **怎么验收一个「文档已入库」？**
   答：不只看上传 200，要三查：MySQL 有 resource 与 chunks、Qdrant 有等量的点且 payload 正确、用原文段落做检索冒烟能命中。
3. **上传慢在哪一步？**
   答：解析 + 切块 + 调 embedding（网络、分批）+ Qdrant 写入，都是同步串行；可改异步后台任务。
