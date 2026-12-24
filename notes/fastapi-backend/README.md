# FastAPI 后端架构

从「能跑通一个接口」到「能交给别人维护的后端」：分层、错误、配置、日志、健康检查，再到注册登录、JWT、文件上传、版本管理、Redis 缓存与模型调用。

## 篇目

| # | 篇 | 一句话 |
| --- | --- | --- |
| 01 | [FastAPI 核心](fastapi-basics.md) | 类型注解即校验：路由、参数、Pydantic、自动文档 |
| 02 | [分层架构](layered-architecture.md) | 路由只接请求，业务在 service，数据在 db |
| 03 | [统一错误处理](error-handling.md) | 一个异常类 + 全局处理器，把报错变成可读、可定位、可追溯的 JSON |
| 04 | [ORM 与 Alembic 迁移](orm-alembic.md) | 表结构写成模型，变更写成迁移脚本 |
| 05 | [配置与日志](config-logging.md) | 环境变量分层加载、敏感信息不入库；日志分级、轮转、按环境切换 |
| 06 | [健康检查与冒烟测试](health-smoke.md) | /health 分存活与就绪；pytest + httpx 在进程内打请求 |
| 07 | [注册安全](password-security.md) | bcrypt 哈希、弱密码规则、注册限流 |
| 08 | [JWT 鉴权](jwt-auth.md) | access / refresh 双令牌，依赖注入取当前用户 |
| 09 | [文件上传规范](file-upload.md) | 类型白名单、大小上限、按用户分目录、内容哈希去重 |
| 10 | [接口版本管理](api-versioning.md) | 兼容优先：路径版本 + 适配层 |
| 11 | [Redis 缓存](redis-cache.md) | Cache-Aside：先读缓存，写库后删缓存 |
| 12 | [调用大模型的最小对话](llm-min-chat.md) | OpenAI 兼容接口 + SSE 流式，最小可用聊天后端 |
| 13 | [后端总结](summary.md) | 一张后端全景图 + 自检清单 |

## 读法

- 01 → 02 → 03 → 04 → 05 → 06 是「骨架」：先能跑，再规范、稳定。
- 07 → 08 → 09 → 10 → 11 → 12 是「安全与扩展」：先保证数据安全，再考虑性能与兼容。
- 13 用来复盘，把前 12 篇串成一条线。

## 主线

```text
请求 → routes（路由/参数/响应） → schemas（Pydantic 校验） → services（业务） → db / ORM → 数据库
                    ↘ 任何一层抛 AppException → exception_handlers → 统一错误 JSON
```

所有接口都走同一套响应外壳 `{code, message, data}`，所有错误都走同一个 `{code, message, detail}`。
