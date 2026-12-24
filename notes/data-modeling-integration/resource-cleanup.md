# 过期资源清理：先删文件，再删记录

## 一句话说清

清理脚本按 `expire_time < NOW()` 取出过期资源，**先删对象存储里的文件，删除成功后再删数据库记录**；单条失败只记日志、回滚这条，不打断整批。

## 要解决的问题

1. 2 小时过期的临时文件、30 天过期的资料，谁来过期删除？
2. 过期了但只删数据库，MinIO 里的对象还在——白占空间，怎么办？
3. 文件已经被人删掉了，再删一次会报错吗？整批会不会中断？
4. 一次有 10 万条过期数据，一条 SQL 全删完还是分批？
5. 清理和正常业务同时跑，会不会互相影响？

## 知识地图

- 触发条件：`expire_time IS NOT NULL AND expire_time < NOW()`
- 单条顺序：`_delete_original_file`（MinIO）→ `db.delete(resource)` → `db.commit()`
- 容错：`except` → `db.rollback()` → `failed_count += 1` → 记日志
- 批处理：按 id 升序取 `batch_size = 500`
- 入口脚本：`scripts/run_expired_resource_cleanup.py`（`--once` 或常驻，每日 03:00）
- 幂等：对象不存在（NoSuchKey / NoSuchObject）视为删除成功

## 核心代码

```python
def cleanup_expired_resources(db: Session, batch_size: int = 500) -> dict[str, int]:
    ...
    while True:
        resources = db.scalars(
            select(Resource)
            .where(Resource.expire_time.is_not(None), Resource.expire_time <= now)
            .order_by(Resource.id.asc()).limit(batch_size)
        ).all()
        ...
        for resource in resources:
            try:
                _delete_original_file(resource.storage_path, ignore_not_found=True)
                db.delete(resource)
                db.commit()
                deleted_count += 1
            except Exception as exc:
                db.rollback()
                failed_count += 1
                main_logger.error("清理过期资源失败: resource_id={}, storage_path={}, error={}", ...)
```

几个决定成败的细节：

1. **WHERE 必须排除 NULL**：`expire_time IS NOT NULL`；SQL 里 `NULL < NOW()` 既不是真也不是假，逻辑要显式。
2. **先删对象再删记录**：如果反过来先删了记录，对象删除失败就再也找不到它（没人知道这个对象该不该删）。
3. **只处理 `minio://` 前缀**：`_delete_original_file` 先判断路径前缀，不是对象存储路径就跳过，不会误删本地文件。
4. **不存在算成功**：删除时对象已不存在（`NoSuchKey` / `NoSuchObject`）当作幂等成功，否则重试永远失败。
5. **单条失败只回滚这一条**：不能因为一条坏数据把整批（甚至整轮循环）拖死。
6. **分批**：一次取 500 条，按主键升序，循环到没有数据为止。

## 过期时间的三个来源

| storage_scene | expire_time | 谁清理 |
| --- | --- | --- |
| 0 长过期 | now + 30 天 | 清理脚本 |
| 1 短过期 | now + 2 小时 | 清理脚本 |
| 2 只提取不存原件 | now + 2 小时 | 清理脚本（本来就没对象，只删记录） |
| 3 永久 | NULL | 永远不清理 |

## 运行方式

```bash
# 跑一次，清完退出
python scripts/run_expired_resource_cleanup.py --once
# 常驻，默认每天 03:00 执行
python scripts/run_expired_resource_cleanup.py
```

## 流程与对比：两种删除顺序

| 场景 | 顺序 | 失败时 |
| --- | --- | --- |
| 过期清理（定时批处理） | 先删对象，再删记录 | 记录还在，下次还能重试 |
| 用户删会话（即时请求） | 先提交数据库删除，再删对象（失败仅记 warning） | 记录没了、对象可能残留，靠巡检兜底 |

两种取舍都合理：清理任务可以接受「这条下次再试」，所以把记录留到最后；用户删除要立刻给出响应，不能因为对象存储抖动而让整个删除失败。

## 常见误区

- **误区：一条 `DELETE ... WHERE expire_time < NOW()` 就完事。** 数据库记录没了，对象还在，成了永远没人知道的孤儿文件。
- **误区：`expire_time` 是 NULL 也当过期处理。** NULL 是「永久」，必须排除。
- **误区：对象不存在直接抛异常。** 那清理就会卡在第一条已删除的对象上反复失败。
- **误区：并发跑两个清理进程。** 要加锁/单实例约束，或者用「删除成功才 commit」的幂等策略容忍重复。

## 自测（带答案）

1. 为什么先删文件再删数据库？—— 删记录后对象就失去索引，删不掉也没人知道；先删对象失败则记录还在，下次可重试。
2. 对象已不存在时要算失败吗？—— 不算，NoSuchKey/NoSuchObject 视为幂等成功。
3. 清理条件为什么需要 `expire_time IS NOT NULL`？—— NULL 代表永久；SQL 里 NULL 比较不成立，但显式排除更清晰。
4. 每批取多少条？为什么？—— 500，按 id 升序；大批量避免长事务与内存占用。
5. 单条失败后怎么处理？—— `db.rollback()`，`failed_count += 1`，记 error 日志，继续下一条。

## 面试题

**Q：对象存储文件与数据库记录，如何保证最终一致？**
A：写入时先传对象再写记录；删除时先删对象再删记录；中间失败都会留下可重试的中间态。另有定时清理作为兜底，把超过有效期的残留回收。

**Q：清理任务应该怎么做成可重入？**
A：条件查询总是取「过期且未删」的记录；删除操作幂等（对象不存在算成功）；单条处理、单条提交；任何时刻中断，重启后继续处理剩下的记录。
