# 分层架构：让每层只做一件事

## 一句话说清

一个接口按「**路由接请求 → schema 做校验 → service 写业务 → db 管数据**」四层拆开：路由不写业务、业务不碰 HTTP、数据库不操心返回格式，任何一层改起来都不牵连其他层。

## 要解决的问题

1. 所有代码都写在一个函数里，为什么越改越乱？
2. 路由、业务、数据访问、请求/响应模型，各应该放什么？
3. 层与层之间的依赖方向怎么定，为什么「只能向下」？
4. 换成 SQLAlchemy 之前和之后，分层有什么不同？

## 知识地图

- 四层的职责边界
- 目录怎么摆：`routes / schemas / services / db`
- 一次请求的完整流向（含异常流）
- 三条设计原则：单一职责、依赖向下、数据隔离
- 「胖路由」与「过度分层」两个极端

## 四层各管什么

| 层 | 目录 | 管什么 | 不管什么 |
| --- | --- | --- | --- |
| 路由层 | `app/routes/` | 接 HTTP：路径、参数、状态码、响应封装 | 业务规则、SQL |
| 校验层 | `app/schemas/` | 请求长什么样、响应长什么样（Pydantic） | 数据库结构 |
| 业务层 | `app/services/` | 判断与流程：唯一性、密码规则、事务 | HTTP 状态码的原生异常 |
| 数据层 | `app/db/` + `app/models` | ORM 模型、Session、查询 | 业务判断、返回格式 |

- `main.py` 只做：建 app、注册中间件/异常处理、挂路由。
- `core/` 放横切：配置、异常、日志、限流、鉴权依赖。
- 三层之间的数据传递用 schema 或普通对象，不把 SQLAlchemy Session 传到路由之外。

## 目录示意

```text
app/
├── main.py                 # FastAPI 实例、路由挂载、异常注册
├── routes/
│   ├── user_routes.py      # APIRouter：只做参数 + 调 service + 包响应
│   ├── auth_routes.py
│   └── upload_routes.py
├── schemas/
│   ├── user_schemas.py     # UserCreateRequest / UserResponse / UserUpdateRequest
│   └── auth_schemas.py
├── services/
│   ├── user_service.py     # UserService.create_user / authenticate_user ...
│   └── upload_service.py
├── db/
│   ├── database.py         # engine、SessionLocal、get_db
│   └── models.py           # User、Role ...（SQLAlchemy）
└── core/
    ├── settings.py         # 配置
    ├── exception_handlers.py
    └── logging_config.py
```

## 一次请求的流向

```text
POST /users {username, password}
  → routes/user_routes.create_user(payload: UserCreateRequest, db: Session)
      ├─ Pydantic 校验失败 ──→ 422（框架自动）
      ├─ UserService.create_user(db, payload)
      │     ├─ 唯一性检查失败 ──→ raise_error(409, ...)
      │     ├─ 密码不合规     ──→ raise_error(400, ...)
      │     ├─ hash_password
      │     └─ db.add / commit / refresh
      └─ StandardResponse(code=0, message="用户创建成功", data=UserCreateResponse(...))
  → 任一 AppException → 全局异常处理器 → {code, message, detail}
```

- 路由层的函数一般只有 3–5 行：**查校参 → 调 service → 包响应**。
- 业务错误以 `raise_error(code, message, detail)` 抛出；HTTP 的 422/500 也由全局处理器统一包装。

## 三条原则

1. **单一职责**：一个函数只干一件事；改密码规则只改 `validate_password_strength`，不动路由。
2. **依赖向下**：routes → services → db；service 不 import routes，db 不 import services。出现反向依赖通常是职责放错了。
3. **数据隔离**：路由不认识 SQL；service 不构造 `JSONResponse`。这样 service 能在脚本、后台任务、测试里直接用。

## 路由层写多厚？

```python
# ✅ 薄路由：只接请求、调 service、组响应
@router.put("/{user_id}", response_model=StandardResponse)
def update_user(user_id: int, payload: UserUpdateRequest, db: DBSession) -> StandardResponse:
    data = UserService.update_user(db, user_id, payload)
    return StandardResponse(code=0, message="用户信息更新成功", data=data)
```

```python
# ❌ 胖路由：校验、哈希、查库、组装全塞在路由里
@router.put("/{user_id}")
def update_user(user_id: int, payload: dict, db: Session = Depends(get_db)):
    if "username" in payload: ...   # 业务规则
    user.password = bcrypt.hashpw(...)  # 安全逻辑
    db.commit()
    return {...}
```

胖路由的后果：别处（脚本、后台任务、另一个接口）想复用这段逻辑，只能复制粘贴。

## 常见误区

- **路由里直接写 SQL**，业务层只剩空壳；换个数据源就崩。
- **service 返回 HTTP 异常对象**（`HTTPException`），导致 service 离不开 FastAPI，测试也要起 Web 环境。
- **每层都重新校验一遍**：schema 只校验格式，业务规则（唯一、合规）放 service。
- **为了分层而分层**：一个只有两个字段的个人项目，硬拆 repository + unit of work + mapper 的代价远大于收益；先按「路由 / 业务 / 数据」三块分。

## 自测（带答案）

1. **唯一性检查放哪一层？** 业务层（`UserService._ensure_username_unique`），因为它依赖查询与规则；schema 管不到数据库。
2. **为什么 service 不抛 `HTTPException`？** 让业务层不依赖 Web 框架，便于测试和其他调用方；统一用 `AppException`/`raise_error`，由全局处理器变成 HTTP 响应。
3. **「依赖向下」被违反的典型表现？** service 里 `from app.routes.user_routes import ...`，或 db 层调用业务函数。
4. **路由函数里的 3–5 行通常是什么？** 取依赖 + 调 service + 构造 `StandardResponse`。
5. **`schemas` 和 `models` 有什么区别？** schemas 是接口契约（Pydantic，出入参）；models 是数据库表映射（SQLAlchemy，含密码哈希等不应外泄的字段）。

## 面试题

- Q：为什么后端要分层？ A：职责分离后改动局部化——改规则只动 service、换数据库只动 db、改接口格式只动 schema/route；也方便单测和复用。
- Q：怎么判断一个函数该放在 service 还是 route？ A：问「换一个调用入口（CLI、后台任务）还需不需要它」——需要就是 service，只需要 HTTP 的就是 route。
- Q：分层后怎么防止「层层转手、啥也没干」？ A：中间层只保留有真实职责的层；简单场景可以合层，宁缺毋滥。
