# 统一错误处理：可读、可定位、可追溯

## 一句话说清

定义**一个业务异常类 + 一个统一抛错函数**，再注册**四个全局处理器**（业务异常、参数校验、HTTPException、兜底 Exception），所有错误最终都变成同一种 JSON：`{code, message, detail}`。

## 要解决的问题

1. 每个接口各自 `return {"error": ...}`，前端要写十种解析逻辑怎么办？
2. 400、401、404、422、500 这些状态码与业务错误怎么统一？
3. 校验失败时 Pydantic 的英文报错怎么变成中文、还能告诉用户「哪个字段」？
4. 生产环境 500 报错里能不能带堆栈？怎么同时让开发能查？

## 知识地图

- 统一响应模型：`StandardResponse` / `ErrorResponse`
- 业务异常：`AppException` + `raise_error`
- 四个全局异常处理器
- 校验错误的中文化（类型 → 文案映射）
- `detail` 里补 path / method：可定位
- 日志记录与 500 兜底

## 两种响应外壳

```python
class StandardResponse(BaseModel):   # 成功
    code: int                         # 0 表示成功
    message: str
    data: Any = None

class ErrorResponse(BaseModel):      # 失败
    code: int                         # 直接使用 HTTP 状态码
    message: str
    detail: Any = None
```

- 成功 `code=0`，失败 `code` 等于 HTTP 状态码（400/401/404/409/422/429/500）。
- `detail` 放结构化信息：`{"field": "password"}`、`{"errors": [...]}`、`{"path": "/auth/login", "method": "POST"}`。
- 所有路由都 `response_model=StandardResponse`，并挂 `responses=common_error_responses`（文档里能看到 400/401/404… 的模型）。

## 业务异常：只抛不改

```python
class AppException(Exception):
    def __init__(self, *, code: int, message: str, detail: Any = None) -> None:
        self.code = code
        self.message = message
        self.detail = detail
        super().__init__(message)

def raise_error(*, code: int, message: str, detail: Any = None) -> None:
    if code < 100 or code > 599:
        raise ValueError("code 必须是合法的 HTTP 状态码(100-599)")
    raise AppException(code=code, message=message, detail=detail)
```

- 业务代码只写 `raise_error(code=409, message="用户名已被占用", detail={"username": username})`。
- 不在业务层构造 `JSONResponse`，也不 import `HTTPException`——Web 细节留给 handler。

## 四个全局处理器

```python
def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppException)             # 业务异常
    async def handle_app_exception(request, exc): ...

    @app.exception_handler(RequestValidationError)   # 参数校验失败 → 422
    async def handle_validation_exception(request, exc): ...

    @app.exception_handler(HTTPException)            # 框架原生异常 → 同构
    async def handle_http_exception(request, exc): ...

    @app.exception_handler(Exception)                # 兜底 → 500
    async def handle_unexpected_exception(request, exc): ...
```

| 异常 | 输出 | 说明 |
| --- | --- | --- |
| `AppException` | `code=exc.code` | 业务显式抛的错，照搬 |
| `RequestValidationError` | 422 | 逐条列出字段与中文原因 |
| `HTTPException` | 原状态码 | FastAPI 内部抛的错也要同一种壳 |
| 其他 `Exception` | 500 | `message="系统开小差了，请稍后再试"`，不暴露堆栈 |

## 校验错误中文化

Pydantic 默认错误长这样：`{"type": "missing", "loc": ["body", "username"], ...}`。

```python
VALIDATION_MESSAGE_MAP = {
    "missing": "该字段为必填项",
    "string_too_short": "长度太短",
    "string_too_long": "长度太长",
    "int_parsing": "必须是整数",
    "greater_than": "必须大于限定值",
    "greater_than_equal": "必须大于等于限定值",
}
# 输出
{"detail": {"errors": [{"field": "username", "message": "该字段为必填项", "type": "missing"}],
            "path": "/auth/register", "method": "POST"}}
```

- `loc` 去掉打头的 `"body"`，拼成 `username` 或 `body.user.username` 路径，方便前端定位到某个输入框。
- 没命中的类型给兜底文案「参数格式不正确」。

## 可定位：detail 里补什么

```python
def _build_detail(request: Request, detail: Any) -> dict:
    base_detail = {"path": request.url.path, "method": request.method}
    ...
    return merged   # 业务 detail + path + method
```

- 至少带 `path`、`method`；业务错误带业务字段（`user_id`、`username` 等）。
- 这样前端/测试看到 response 就知道是哪个接口、哪个字段出的问题。

## 可追溯：日志与 500 兜底

- 每个 handler 都 `main_logger.error/critical(..., exc_info=True)`：**响应不给人看堆栈，日志里必须有**。
- 500 响应只给 `{"detail": {"exception_type": "ZeroDivisionError"}}`，不把堆栈、SQL、文件路径回给客户端。
- 生产环境 500 用 `critical` 级，会进单独的错误日志文件。

## 流程

```text
业务代码 raise_error(409, ...)
   → exception_handlers.handle_app_exception
      → 打日志 → _build_detail(request, exc.detail) → _json_error_response
         → JSONResponse(status_code=409, content={code, message, detail})
参数校验失败
   → RequestValidationError → 422 → detail.errors 中文化 → 同构 JSON
未知异常
   → Exception → critical 日志 → 500 → 通用文案
```

## 常见误区

- **直接把 `str(exception)` 回给客户**：泄露 SQL、路径、堆栈。
- **业务层 `raise HTTPException(400, "用户名已存在")`**：业务层绑死框架，且散落各处的状态码让前端难统一。
- **只处理 AppException**：Pydantic 的 422 和框架的 404（路由不存在）不走它，结构不一致。
- **500 返回 200**（前端能统一解析但监控/告警全失效）。
- **`detail` 里塞了 `body` 原文**：可能把密码打进日志或响应。

## 自测（带答案）

1. **成功响应里 code 是多少？失败响应呢？** 成功 `code=0`；失败 `code` 用 HTTP 状态码。
2. **为什么还要给 `HTTPException` 注册 handler？** 框架/第三方库自己会抛 `HTTPException`，不处理就会返回 FastAPI 默认的 `{"detail": "..."}`，结构与业务错误不一致。
3. **`RequestValidationError` 的 detail 里有什么？** `errors: [{field, message, type}]` + `path` + `method`。
4. **500 的错误细节放哪？** 日志（`exc_info=True`）；响应只给 `exception_type` 与通用文案。
5. **`raise_error` 里为什么要校验 code 范围？** 防止误把业务码（如 1001）当成 HTTP 状态码返回。

## 面试题

- Q：为什么要设计统一的错误响应结构？ A：前端只写一套拦截器就能解析；监控按 code 统计；文档里能预览；比每个接口各自发挥更容易维护。
- Q：业务异常和 HTTP 异常怎么分工？ A：业务层只抛业务异常；HTTP 层由 handler 翻译成状态码；两者用同一种响应体。
- Q：全局异常处理器会吞掉异常吗？ A：要打日志（带 `exc_info`）；如果不打，问题就真的消失了。兜底 500 必须 `critical`/`error` 记录。
