# 版本管理：接口变了，老客户端怎么办

## 一句话说清

接口版本管理是**给「不兼容的变更」留一条旧路**：新契约放 `/v2`，老客户端继续走 `/v1` 或自动适配层，直到确认没人用了再下线。没有版本管理的接口，改一次就让所有旧调用方一起崩。

## 要解决的问题

1. 接口要改字段名/改返回结构，但老用户还在用，怎么改不出事故？
2. 版本号放哪：路径、请求头还是查询参数？各有什么取舍？
3. 哪些改动算「不兼容」，必须升版本？哪些直接改就行？
4. 两个版本并存期间代码怎么写（复制一份路由？还是共用一个处理层）？
5. 老版本什么时候能删？

## 知识地图

- 什么是不兼容变更（breaking change）
- 三种版本号位置：路径 / Header / Query
- 路由层双挂载 + 适配层（compat）
- 版本下线与废弃提示
- 与文档、客户端的关系

## 不兼容变更清单

| 改动 | 是否 breaking |
| --- | --- |
| 删字段 / 改字段名 / 改类型（string → int） | ✅ 要升版本 |
| 新增**必填**字段 / 收窄取值范围 | ✅ |
| 改错误码语义、改分页结构 | ✅ |
| 新增**可选**字段 / 新增接口 | ❌ 可直接加 |
| 新增可选请求参数（有默认值） | ❌ |
| 改内部实现、性能优化，输出不变 | ❌ |

## 版本号放哪

| 位置 | 例 | 优点 | 缺点 |
| --- | --- | --- | --- |
| **路径**（主流） | `POST /v1/users` | 直观、可缓存、可路由、Swagger 分组清楚 | 同一资源多个 URL |
| Header | `Accept-Version: 1.0` | URL 干净 | 不好调试、缓存不明显 |
| Query | `?version=1` | 易测试 | 污染 URL、易忘带 |
| 子域名 / 域名 | `api.v2.example.com` | 完全隔离 | 基础设施成本高 |

本项目选路径：`app/api/v1/`、`app/api/v2/` 各一组路由，在 `main.py` 统一 `app.include_router(v1_router, prefix="/api/v1")`。

## 两个版本并存怎么写

```python
# app/api/v1/users.py —— 老契约：返回 {"id", "name"}
@router.get("/users/{user_id}")
def get_user_v1(user_id: int, db: DBSession):
    user = UserService.get_user(db, user_id)
    return {"id": user.id, "name": user.username}          # 老字段

# app/api/v2/users.py —— 新契约：username / created_at / page
@router.get("/users/{user_id}")
def get_user_v2(user_id: int, db: DBSession):
    user = UserService.get_user(db, user_id)
    return {"id": user.id, "username": user.username,
            "created_at": user.create_time, "page": None}

# main.py
app.include_router(users_v1.router, prefix="/api/v1")
app.include_router(users_v2.router, prefix="/api/v2")
```

- **共享业务层**（Service），路由只做**输出形状适配**；不要把业务逻辑复制两份。
- 另一种写法：同一路由内按版本号适配：`if compat == "v1": return old_shape(data)`，用一个 `compat` 参数/中间件把两种契约映射出去。
- 兼容期的字段可以并存一小段时间（v2 同时返 `name` 与 `username`），等客户端都升级后再删旧字段。

## 废弃与下线

```python
@router.get("/users/{user_id}", deprecated=True)          # OpenAPI 标注
def get_user_v1(response: Response, ...):
    response.headers["Deprecation"] = "true"
    response.headers["Sunset"] = "Wed, 01 Jul 2026 23:59:59 GMT"
    response.headers["Link"] = '</api/v2/users/1>; rel="successor-version"'
```

- 下线顺序：**公告 → 打 Deprecation/Sunset 响应头 → 监控旧版本调用量 → 归零 → 删除**。
- 只看到「没人报错」不等于没人用；要有 `v1` 的访问计数（日志/指标）再决定删。
- 文档上标注 `deprecated=True`，Swagger 会自动划线提示。

## 常见误区

- **改了返回就去改老路径**：不叫版本管理，叫事故。要么加可选字段（向后兼容），要么上 v2。
- **复制一整套 handler + 逻辑分别维护两份**：两版行为慢慢漂移，修 bug 只修一半。
- **给接口加版本但文档不写**：调用方不知道有 v2。
- **版本号无限膨胀**：小改动不需要升版本，只在 breaking change 时升。
- **以为 URL 带 /v1 就是版本管理**：只是位置，关键是有没有共存与升级路径。

## 自测（带答案）

1. **「新增一个可选返回字段」要不要升版本？** 不用——老客户端会忽略未知字段（除非它做了严格校验）。改字段名要升。
2. **三种版本号位置哪个对缓存最友好？** 路径；同一 URL 永远对应同一契约，CDN 可以放心缓存。
3. **老版本下线前要看什么？** 监控旧版本调用量是否归零 + 公告期已满 + Deprecation/Sunset 头已打。
4. **双版本并存怎么避免重复逻辑？** 业务放在 Service 层复用，只在路由/适配层做字段映射。
5. **什么操作一定算 breaking？** 删字段、改类型、新增必填参数、改错误语义/分页结构。

## 面试题

- Q：为什么很多 API 用 `/v1/` 路径而不是版本头？ A：直观可调试、可路由可缓存、网关和文档都容易按版本切；缺点是 URL 不唯一。
- Q：怎么做到平滑升级？ A：新版本并存 → 旧版打 deprecated + Sunset → 监控调用 → 归零下线；客户端侧用渐进发布、双读校验。
