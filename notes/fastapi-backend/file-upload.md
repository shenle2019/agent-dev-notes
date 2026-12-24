# 文件上传规范：类型、大小、目录、去重

## 一句话说清

上传接口先做**四道校验**（文件名、后缀+MIME 白名单、大小上限、场景/用途枚举），再用**内容哈希**在「用户维度」去重：`(user_id, file_hash)` 命中就复用旧资源，不重复写对象存储；对象键里带用户 id 与哈希。

## 要解决的问题

1. 用户上传一个 `.exe` 改名叫 `.png`，怎么挡？
2. 有人传 2 GB 的文件占满磁盘，怎么挡？
3. 所有文件都塞一个目录，怎么隔离、怎么命名？
4. 同一个文件反复上传十次，对象存储里要存十份吗？
5. 头像、学习资料、简历……不同用途、不同保存时长怎么区分？

## 知识地图

- 接收：`UploadFile = File(...)` + `Form()` 参数
- 校验：扩展名 → MIME → 大小 → 枚举
- 去重：MD5 + `(user_id, file_hash)` 唯一
- 对象键：`user_{id}/{folder}/{hash}{ext}`
- 资源分类：`resource_type`、`storage_scene`、`upload_purpose`
- 存哪：MinIO 对象存储 + 数据库元数据

## 路由：只接参数

```python
@router.post("/upload/file", status_code=201, response_model=StandardResponse)
def upload_file(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    storage_scene: Annotated[int, Form()] = 0,    # 0 长过期 1 短过期 2 仅提取 3 永久
    upload_purpose: Annotated[int, Form()] = 0,   # 0 普通资源 1 用户头像
    doc_category: Annotated[str | None, Form()] = None,
    file: UploadFile = File(...),
) -> StandardResponse:
    resource, is_deduplicated = UploadService.save_file(
        db=db, user=current_user, file=file,
        storage_scene=storage_scene, upload_purpose=upload_purpose, doc_category=doc_category,
    )
    ...
```

- 上传必须登录：`Depends(get_current_user)`，文件归当前用户。
- `UploadFile` 是异步可读的流对象；`Form()` 用来带非文件的表单字段。
- 需要 `pip install python-multipart`，FastAPI 才收得了 multipart。

## 校验四道关

```python
ALLOWED_IMAGE_EXTENSIONS = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".gif": "image/gif"}
ALLOWED_DOCUMENT_EXTENSIONS = {".pdf": "application/pdf", ".txt": "text/plain", ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}
ALLOWED_AUDIO_EXTENSIONS = {".mp3": "audio/mpeg", ".wav": "audio/wav", ".m4a": "audio/mp4"}

MAX_FILE_SIZE = 50 * 1024 * 1024     # 50 MB
```

| 关 | 检查 | 失败 |
| --- | --- | --- |
| 文件名 | 不能为空；取后缀并转小写 | 400 |
| 扩展名白名单 | 后缀在 `ALLOWED_EXTENSIONS` | 400 |
| MIME 一致 | 上传的 `content_type` 与后缀对应表相符 | 400 |
| 大小 | 超过 `MAX_FILE_SIZE` | **413** |
| 枚举 | `storage_scene`、`upload_purpose` 合法 | 400 |

- 「后缀 + MIME 都检查」比只查后缀稳（但 MIME 也能伪造，真要安全还要看文件头魔数）。
- 大小要在**写入存储前**判断，不能先落盘再检查。
- 代码里注意：常量是 50MB，旁边注释写「10MB」——**以常量为准**，注释过期是常见坑。

## 去重：内容哈希

```python
import hashlib
md5 = hashlib.md5()
for chunk in iter(lambda: f.read(1024 * 1024), b""):
    md5.update(chunk)
file_hash = md5.hexdigest()
```

```text
1. 算 md5
2. 查 (user_id, file_hash) 是否已有资源
3. 有 → 复用：更新 storage_scene / upload_purpose / expire_time，返回 is_deduplicated=True
4. 无 → 存对象（scene=2 仅提取时不存原文件）→ 写 resources 表 → 返回 is_deduplicated=False
5. 并发撞车：唯一索引兜底 → IntegrityError → rollback → 回查已存在资源 → 当重复返回
```

- 去重键是 **`(user_id, file_hash)`**：同一用户同内容只存一份，不同用户互不影响（隐私隔离）。
- 哈希算的是**内容**，与文件名无关；改名后重传仍会命中。
- MD5 做内容指纹够用（此处防重复不是防篡改）；要防碰撞可换 SHA-256。
- 去重命中时仍要**刷新过期时间/场景**：文件被再引用一次，生命周期要续上。
- 并发写入靠数据库唯一约束兜底，而不是「先查后写」就算完（中间有竞态）。

## 对象键与目录

```python
def _build_object_key(user_id, md5_hash, file_ext, resource_type, storage_scene) -> str:
    # 仅提取场景用虚拟目录
    ...
    return f"user_{user_id}/{resource_folder}/{md5_hash}{file_ext}"
```

- 按用户分目录：路径里带 `user_<id>`，天然隔离且好清理。
- 文件名用哈希：不会重名，不带原始文件名（避免中文/特殊字符与注入问题）。
- 数据库存的是 `storage_path`（对象键），**原件在 MinIO**，数据库只存元数据。

## 资源的三组枚举

| 字段 | 取值 | 含义 |
| --- | --- | --- |
| `resource_type` | 0 文件 / 1 图片 / 2 音频 | 由后缀推断 |
| `storage_scene` | 0 长过期 / 1 短过期 / 2 仅提取 / 3 永久 | 决定保存时长与是否存原件 |
| `upload_purpose` | 0 普通资源 / 1 用户头像 | 头像才写 `users.avatar` |

- 文档类上传成功后还会走一步：把文本送进 RAG 向量库（图片/音频跳过）。
- 「仅提取」场景：原文件不落对象存储，只把提取到的文本留下，节省空间。
- 返回 `UploadResponse`：`resource_id`、`file_path`、`file_hash`、`resource_type`、`storage_scene`、`is_deduplicated`、`expire_time` 等。

## 常见误区

- **只查后缀不查 MIME**，或只看 Content-Type（客户端可随意伪造）。
- **整文件读进内存**再判断大小：大文件直接 OOM；应分块读、边读边算哈希。
- **先写文件再校验**：非法文件已落盘。
- **全局去重（不看 user_id）**：A 用户的文件被 B 用户「命中」，隐私泄露。
- **路径用原始文件名拼接**：`../../etc/passwd` 目录穿越。
- **上传接口不鉴权**：谁都能往你对象存储里塞文件。

## 自测（带答案）

1. **大小超限的状态码？** 413（Payload Too Large）。
2. **去重键为什么带 user_id？** 私有文件不能跨用户复用，否则会命中别人的资源。
3. **为什么用哈希当文件名？** 天然唯一、规避特殊字符与路径穿越，删除/核对也方便。
4. **「仅提取」场景存哪？** 不存原文件到对象存储，只入库提取出的内容。
5. **并发重复上传怎么办？** 数据库 `(user_id, file_hash)` 唯一约束兜底：IntegrityError → 回滚 → 回查 → 返回已存在。

## 面试题

- Q：文件上传怎么保证安全？ A：鉴权、扩展名+MIME 白名单、大小限制、按用户分目录、随机/哈希文件名、存储侧不执行、必要时病毒扫描。
- Q：对象存储和数据库各存什么？ A：对象存储存文件实体（返回对象键/path）；数据库存元数据（归属、类型、哈希、场景、过期时间）。
- Q：怎么做秒传/去重？ A：客户端或服务端算内容哈希，查已有记录；命中就复用并返回相同资源，省去重复存储。
