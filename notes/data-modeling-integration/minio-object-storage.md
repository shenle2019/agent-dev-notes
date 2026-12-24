# MinIO 对象存储：把文件本体请出数据库

## 一句话说清

文件本体不存数据库，放进 **MinIO**（S3 兼容对象存储）；数据库只留 `resources` 元数据与 `minio://bucket/key` 路径，读的时候再用客户端取对象。

## 要解决的问题

1. 用户上传的 PDF 存到哪？服务器本地目录行不行？
2. MinIO 怎么装、怎么起、怎么建桶？
3. 服务端怎么拿到对象存储的连接参数？
4. 上传一个文件，代码里依次发生了什么？
5. 上传失败、桶不存在、对象不存在，分别怎么处理？

## 知识地图

- 安装与启动：`minio.exe server <data-dir> --console-address ":9001"`
- 配置：`MINIO_ENDPOINT / MINIO_ACCESS_KEY / MINIO_SECRET_KEY / MINIO_BUCKET / MINIO_SECURE`
- 客户端：S3 兼容协议（Python 用 `minio` 库）
- 对象键：`user_<id>/<folder>/<md5><ext>`
- 服务方法：`save_file` → `_validate_file` → `_calculate_md5` → `_upload_to_minio` → `_build_expire_time`

## 为什么不是本地目录

| 方案 | 优点 | 问题 |
| --- | --- | --- |
| 服务器本地目录 | 简单、直接 `open()` | 多实例不共享、迁移要拷文件、备份麻烦 |
| 对象存储（MinIO/S3） | HTTP 接口、可扩展、和云上 S3 同协议 | 多一个服务要运维、路径要靠约定 |

对象存储的接口是标准 S3 协议，将来换云厂商存储桶，代码基本不动。

## 安装与启动

```powershell
minio.exe server D:\minio-data --console-address ":9001"
```

- 默认账号密码是 `minioadmin / minioadmin`（示例环境用默认，生产必须改）。
- 控制台在 9001 端口，API 在 9000 端口；先建好桶，或者代码里自动建桶（`auto_create_bucket=True`）。

## 配置：全部走环境变量

```
MINIO_ENDPOINT=127.0.0.1:9000
MINIO_ACCESS_KEY=minioadmin
MINIO_SECRET_KEY=minioadmin
MINIO_BUCKET=agent-resources
MINIO_SECURE=false
```

放进 `core/config.py` 的 settings，代码里用 `settings.minio_bucket` 等取值。密钥不进代码仓库。

## 上传方法拆解

```python
def _upload_to_minio(file: UploadFile, file_size: int, object_key: str) -> None:
    client = MinioStorageService.get_client()
    try:
        MinioStorageService.put_object(
            client=client, bucket_name=settings.minio_bucket,
            object_name=object_key, data=file.file, length=file_size,
            content_type=file.content_type or "application/octet-stream",
            auto_create_bucket=True,
        )
    except S3Error:
        raise_error(code=500, message="MinIO 上传失败")
    except Exception:
        raise_error(code=500, message="对象存储服务不可用")
    file.file.seek(0)   # 上传读完流后回到开头，别让后续读取拿到空内容
```

- `put_object` 的 `length` 必须给对，S3 协议要求知道对象大小。
- `file.file` 是底层流；读完之后 `seek(0)` 复位，否则后面再读就没了。
- 异常分两类：`S3Error` 是对象存储的业务错误（如桶不存在、鉴权失败）；其他 `Exception` 是连接层面的不可用。**两种都给 500，但消息不同**，方便排错。

## 上传服务的四步

| 步骤 | 方法 | 做什么 |
| --- | --- | --- |
| ① 校验 | `_validate_file` | 扩展名白名单、MIME 一致、大小 ≤ 50MB、场景/用途枚举合法 |
| ② 哈希 | `_calculate_md5` | 读文件内容算 MD5，用于去重 |
| ③ 上传 | `_upload_to_minio` | 按对象键写入 MinIO（scene=2 跳过） |
| ④ 算过期 | `_build_expire_time` | 由 storage_scene 决定 expire_time |

### `_build_expire_time` 的细节

```python
now = datetime.utcnow() + timedelta(hours=8)   # UTC 转北京时间
if storage_scene in {SHORT, EXTRACT_ONLY}:      # 1 / 2
    return now + timedelta(hours=2)
if storage_scene == LONG:                        # 0
    return now + timedelta(days=30)
return None                                      # 3 永久
```

- 用 `datetime.utcnow()` 要小心：它返回 UTC，直接写进库会「差 8 小时」，这里显式 +8。
- 永久返回 `None`，与「过期时间已过」区分开。

## 流程与对比

```
POST /upload/file  (multipart: file + storage_scene + upload_purpose + doc_category)
  → UploadService.save_file(...)
  → 校验通过 → 算 MD5 → 查重（命中直接返回）
  → 未命中 → 上传 MinIO（scene=2 只提取）→ 写 resources → 返回 resource_id
```

## 常见误区

- **误区：上传成功就可以不看 MinIO。** 只在数据库留了记录而对象没传上去（或传了但桶不对），后面读文件一定 404。验收要查对象是否存在。
- **误区：忘记 `seek(0)`。** 流被读完后再用，拿到的是空内容。
- **误区：把 access key / secret key 写进代码。** 都放环境变量，代码里用 settings。
- **误区：`storage_scene=2` 也照样上传对象。** 这类文件「只提取文本不存原件」，传了就是白占空间还带过期清理隐患。
- **误区：以为 500 都一样。** 「MinIO 上传失败」（S3 层面）与「对象存储服务不可用」（连不上）排错方向完全不同。

## 自测（带答案）

1. MinIO 默认 API 端口和控制台端口分别是多少？—— 9000 与 9001。
2. 连接参数放哪？—— 环境变量 / settings；密钥不入库、不进代码。
3. 对象键长什么样？—— `user_<id>/<folder>/<md5><ext>`。
4. 上传前要经过哪些校验？—— 文件名/后缀白名单/MIME/大小（50MB）/枚举（scene、purpose）。
5. 为什么 `_upload_to_minio` 最后要 `file.file.seek(0)`？—— 流读完已到末尾，复位才能被后续读取。

## 面试题

**Q：为什么数据库不直接存文件二进制？**
A：会让库体积暴涨、备份恢复变慢、读写放大。对象存储专门做大文件，数据库只存元数据与路径，各司其职。

**Q：对象存储上传不是事务性的，怎么保证「库里有记录，桶里有对象」？**
A：常规做法是先传对象再写库，失败时删除已传对象；或者在库记录里带状态字段，再由定时对账任务核对。本项目的做法是上传成功后才写资源记录，读文件时容错 404/不存在。
