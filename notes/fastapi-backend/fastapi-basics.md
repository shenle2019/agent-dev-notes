# FastAPI 核心：类型注解即校验

## 一句话说清

FastAPI 把**路由、参数声明、数据校验、接口文档**压在一份带类型注解的函数里：写一个 `def get_user(user_id: int)`，框架就替你做路径参数解析、类型转换、失败 422 和 Swagger 文档。

## 要解决的问题

1. 一个接口的路径参数、查询参数、请求体分别怎么写？
2. 为什么写法普通函数就能自动得到校验和文档？
3. 路由怎么分组？`APIRouter` 和 `include_router` 各管什么？
4. 依赖注入 `Depends` 能替我们做什么？

## 知识地图

- FastAPI = Starlette（Web 层）+ Pydantic（校验层）
- 路径参数 / 查询参数 / 请求体 / 响应模型
- `APIRouter` 与 `app.include_router`
- 依赖注入 `Depends`
- 自动文档 `/docs`、`/redoc`
- 启动命令与状态码

## 最小可跑

```python
# main.py
from fastapi import FastAPI, Path, Query
from pydantic import BaseModel, Field

app = FastAPI(title="Demo")

class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=20)
    age: int = Field(ge=1, le=150)

@app.get("/users/{user_id}")
def get_user(
    user_id: int = Path(gt=0),
    with_avatar: bool = Query(default=False),
):
    return {"user_id": user_id, "with_avatar": with_avatar}

@app.post("/users", status_code=201)
def create_user(payload: UserCreate):
    return {"username": payload.username, "age": payload.age}
```

```bash
pip install fastapi uvicorn
uvicorn main:app --reload          # 代码改动自动重启
# 浏览器打开 http://127.0.0.1:8000/docs
```

- `uvicorn main:app`：`main` 是模块，`app` 是模块里的 FastAPI 实例。
- `--reload` 只适合开发；生产直接用多 worker / 容器。

## 三类参数

| 位置 | 写法 | 例子 |
| --- | --- | --- |
| 路径参数 | 路由里带 `{name}`，函数里同名声明 | `/users/{user_id}` → `user_id: int` |
| 查询参数 | 函数参数不在路径里 | `?page=1&size=10` → `page: int = 1` |
| 请求体 | 参数类型是 Pydantic `BaseModel` | `POST` 的 JSON 体 → `payload: UserCreate` |

- 参数类型写错（如 `user_id=abc`）→ FastAPI 自动返回 **422**，不是 500。
- 在 `Path` / `Query` / `Field` 里加约束（`gt=0`、`min_length=3`）比在函数体里写 `if` 更省事，文档里也会显示。
- 可选查询参数：`page: int = 1` 或 `size: int | None = None`。

## 自动文档

- `/docs`：Swagger UI，能直接点「Try it out」发请求。
- `/redoc`：另一种只读文档。
- `/openapi.json`：OpenAPI 描述，前端、测试、下游工具都用它。
- 文档来自**你的类型注解**——注解写得越准，文档越准；用 `dict` 糊过去，文档也就糊了。

## 路由分组

```python
# app/routes/user_routes.py
from fastapi import APIRouter

router = APIRouter()

@router.get("/{user_id}")
def get_user(user_id: int): ...

# app/main.py
from fastapi import FastAPI
from app.routes import user_routes

app = FastAPI()
app.include_router(user_routes.router, prefix="/users", tags=["users"])
```

- `prefix` 统一前缀，`tags` 用作文档里的分组。
- 一个 `APIRouter` 一个业务域：用户、认证、上传各自成文件。
- 路由文件里**不写 `FastAPI()`**，只写 `APIRouter()`。

## 依赖注入 Depends

```python
from fastapi import Depends

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@app.get("/items")
def list_items(db: Session = Depends(get_db)): ...
```

- 依赖放在函数参数上，FastAPI 每次请求自动调用，调用顺序由框架保证。
- 依赖可以**层层嵌套**（鉴权依赖里再依赖取数据库）；也可以复用（路由级 `dependencies=[...]`）。
- 带 `yield` 的依赖：`yield` 之前是准备，之后是收尾（关闭 Session）。

## 统一响应外壳

- 成功：`{"code": 0, "message": "...", "data": {...}}`
- 失败：`{"code": 400, "message": "...", "detail": {...}}`
- `code = 0` 表示成功（业务码），HTTP 状态码单独看 `response.status_code`。

```python
class StandardResponse(BaseModel):
    code: int
    message: str
    data: Any = None
```

## 常见误区

- **把校验写在函数体里**：`if not user_id: raise HTTPException(...)` 也能跑，但失去自动 422、文档和约束声明。
- **直接返回 ORM 对象**：Pydantic 读不到会报错，或顺手把密码哈希暴露出去；要先 `model_validate`。
- **一个文件塞几百个路由**：改一行牵动整文件；应按业务域拆 `APIRouter`。
- **把 `uvicorn app.main:app --reload` 当生产启动命令**。
- **忘记 `response_model`**：返回了不该返回的字段，文档里也不显示。

## 自测（带答案）

1. **FastAPI 做校验靠的是什么？** Pydantic：函数参数的类型注解被解析成字段，类型不符/约束不满足时自动抛 `RequestValidationError`，返回 422。
2. **`APIRouter` 里不写前缀，前缀写在哪？** 写挂载处：`app.include_router(router, prefix="/users")`。
3. **`Depends(get_db)` 写在参数里，请求结束时会怎样？** 带 `yield` 的依赖走 `finally`，Session 被关闭。
4. **`/docs` 的文档从哪里来？** 从路由签名、Pydantic 模型和 OpenAPI 描述自动生成。
5. **422 和 400 的差别？** 422 = 请求体/参数不符合 schema（框架自动拦），400 = 业务校验不过（自己抛）。

## 面试题

- Q：FastAPI 和 Flask 最大差别？ A：FastAPI 基于 ASGI、支持异步；把类型注解拿来做请求校验和序列化；自动生成 OpenAPI 文档。
- Q：ORM 对象能直接当响应模型吗？ A：不推荐，要用 Pydantic 模型声明返回字段（`response_model`），避免泄露内部字段。
- Q：为什么把数据库会话做成依赖而不在函数里开？ A：依赖注入能统一生命周期、方便替换与测试，也允许鉴权/事务等横切逻辑复用。
