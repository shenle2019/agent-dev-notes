# 后端总结：一张全景图与上线自检清单

## 一句话说清

一个能交付的后端 = **一条请求穿过的固定路径**（路由 → 校验 → 业务 → 数据）+ **横切的四件套**（错误、配置、日志、鉴权）。把这两样搭稳了，功能就是往里加路由和 service。

## 要解决的问题

1. 把前面 12 篇串成一条线：一个请求从进门到返回到底经过了什么？
2. 上线前要过哪些检查，才敢说「这后端能用」？
3. 每个模块的职责边界在哪，哪些代码该放哪层？
4. 遇到新需求（比如加一个「导出报表」接口）照什么套路写？

## 知识地图（全景）

```text
                    ┌────────────── 横切：配置 Settings / 日志 loguru / 统一错误 / 鉴权 get_current_user ──────────────┐
客户端 ──HTTP──► main.py (CORS、lifespan、异常处理器、静态目录)
                   │
                   ├─ /health/live · /health/ready ────► 存活/就绪（DB ping）
                   │
             ┌─────┴─────┬──────────┬───────────┬──────────┬─────────┐
             ▼           ▼          ▼           ▼          ▼         ▼
          /users      /auth      /upload     /chat      /...     版本 v1/v2
             │           │          │           │
         schemas      schemas    UploadFile  StreamingRequest      （Pydantic 入参校验）
             │           │          │           │
         services ◄──────┴──────────┴───────────┘
             │  UserService / UploadService / StreamChatService / RagService …
             ▼
      db：SessionLocal / ORM 模型 / Alembic 迁移 ──► MySQL
      外部：MinIO（文件） Redis（缓存/限流） LLM API（DeepSeek）
```

| 层 | 放什么 | 不放什么 |
| --- | --- | --- |
| `routes/` | 路由、参数、`Depends`、调用 service、包 `StandardResponse` | 业务判断、SQL |
| `schemas/` | Pydantic 请求/响应模型、字段校验 | 数据库对象 |
| `services/` | 业务编排、事务、`raise_error` | HTTP 细节（`Request`/`Response` 尽量不碰） |
| `db/` | 引擎、会话、ORM 模型 | 业务逻辑 |
| `core/` | 配置、日志、异常、鉴权依赖、限流、Redis 客户端 | 某个业务专属的代码 |

## 一条请求的完整旅程（以「注册」为例）

```text
POST /auth/register  {username, password}
  1. main.py：CORS → 路由匹配 → 依赖解析
  2. rate_limit_dep(5,60,"auth_register")         —— 同 IP 60 秒最多 5 次，超出 429
  3. Pydantic 校验（长度、必填、类型）              —— 不过 → 422 → RequestValidationError 处理器 → {code:422, message:"请求参数校验失败", detail:[{field,message,type}]}
  4. UserService.create_user
        · _ensure_username_unique → 重名 → raise_error(409, "用户名已被占用")
        · validate_password_strength → 弱 → raise_error(400, ..., {"field": "password"})
        · hash_password(bcrypt) → 写 users 表 → commit
  5. return StandardResponse(code=0, message="注册成功", data=UserCreateResponse(user=...))
```

任何一层抛 `AppException`，都会被 `register_exception_handlers` 接住，变成统一的：

```json
{"code": 409, "message": "用户名已被占用", "detail": {"path": "/auth/register", "method": "POST"}}
```

## 上线自检清单

| 类别 | 检查项 | 对应篇 |
| --- | --- | --- |
| 基础 | `/docs` 打得开；`/health/live` 200；`/health/ready` 在 DB 正常时 200、断开时 503 | 06 |
| 校验 | 必填缺失/类型错 → 422 且 detail 指明字段；越界值被 Pydantic 拦 | 01 / 03 |
| 错误 | 业务错误都走 `AppException`，HTTP 状态码与 `code` 语义一致；500 不泄露堆栈 | 03 |
| 配置 | 密钥全在环境变量；`.env` 不入库；缺 `MYSQL_URL`/`JWT_SECRET` 启动即失败 | 05 |
| 日志 | 控制台 + 文件轮转（10MB/7 天，错误 30 天）；生产不 debug；异常带堆栈 | 05 |
| 鉴权 | 无 token / 过期 / 篡改 → 401；refresh 不能当 access 用；注销后 token 失效路径已确认 | 07 / 08 |
| 密码 | bcrypt 哈希存储；**不存明文**；弱密码被拒；错误提示不区分「用户不存在」与「密码错」 | 07 |
| 上传 | 白名单（后缀+MIME）、50MB 上限 413、按 user 分目录、哈希命名、同用户同内容去重 | 09 |
| 兼容 | breaking change 走新版本；旧版本有 Deprecated/Sunset 提示与调用量监控 | 10 |
| 缓存 | 读缓存未命中回填；写库后删缓存；Redis 异常降级不阻断主链路 | 11 |
| AI | key 只在服务端；超时与 max_tokens 有上限；流式错误发 error 事件而不是 500 | 12 |
| 测试 | 至少一条 smoke：健康检查、列表、CRUD、上传（httpx ASGITransport 进程内跑） | 06 |

## 按套路加一个新接口

```text
1. 定契约：方法、路径、入参、返回、错误码（写进 schemas）
2. 路由：@router.post("/reports/export", status_code=201)
       参数用 Annotated[int, Query(ge=1)] 这类声明 → 校验与 Swagger 自动来
3. 业务：Service 里做校验与编排，抛 raise_error(code, message, detail)
4. 数据：ORM 查询/写入；表结构有变化 → alembic revision --autogenerate → upgrade head
5. 响应：StandardResponse(code=0, message="...", data=...)
6. 测试：新增一条 smoke（正常 + 至少一个错误分支）
7. 文档：OpenAPI 自动更新；不兼容变更另开版本
```

## 常见误区（全局）

- **路由里写业务**：今天能跑，明天没人改得动。
- **一个接口一个 try/except 自己拼错误 JSON**：迟早字段不统一。
- **缺校验、缺鉴权、缺限流**：三件事都是「被打了才想起来」。
- **把密钥放代码 / 之前说过的配置默认值**：一旦进 git 历史就洗不掉。
- **不留健康检查**：上线后只能靠用户的报错知道挂了。

## 自测（带答案）

1. **一个请求从进门到返回要经过哪几层？** 路由（+依赖）→ Pydantic 校验 → service → db/ORM → 响应；任何层异常 → 全局处理器 → 统一错误 JSON。
2. **`/health/live` 和 `/health/ready` 的区别？** live 只看进程活着（不查依赖）；ready 查关键依赖（DB）是否可用，不能就 503。
3. **新接口要改表结构，先做什么？** 改 ORM 模型 → `alembic revision --autogenerate -m "..."` → 审一遍 → `alembic upgrade head`。
4. **上线前哪三件事最容易被忽略？** 密钥/配置是否泄露、错误响应是否统一、鉴权与限流是否齐全。
5. **为什么缓存和 LLM 故障不能让接口 500？** 它们是外部依赖，要做降级/兜底，保证主链路可用。

## 面试题

- Q：FastAPI 项目分层怎么分？ A：routes（路由/参数）→ schemas（校验与响应模型）→ services（业务）→ db（ORM/会话）；core 放配置/日志/异常/鉴权/限流等横切件。
- Q：这个后端的安全防线有哪些？ A：bcrypt 存哈希+弱密码策略+注册登录限流；JWT 双令牌与 typ 校验；上传白名单+大小限制+按用户隔离+去重；错误信息不泄露内部细节；敏感配置走环境变量。
- Q：怎么保证一个接口改坏了能被发现？ A：统一错误响应约定 + smoke 测试在进程内用 httpx 打真请求 + 健康检查 + 日志含 request_id；不兼容变更走版本。
