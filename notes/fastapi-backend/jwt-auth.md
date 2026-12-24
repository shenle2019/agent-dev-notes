# JWT 鉴权：access / refresh 双令牌

## 一句话说清

JWT 是一种**带签名的自包含令牌**：登录后服务端用密钥签发 `header.payload.signature`，之后客户端每次带 `Authorization: Bearer <token>`，服务端验签 + 检查过期就知道「谁在请求」——不用查会话表。服务端用 **HTTPBearer + 依赖注入**把它变成 `get_current_user`。

## 要解决的问题

1. HTTP 是无状态的，怎么让服务器知道「这次请求是登录过的某个人发的」？
2. JWT 由哪几部分组成？签名防的是什么？
3. 怎么防止 token 过期后用户被频繁踢下线？为什么要 refresh token？
4. Token 里能放什么、不能放什么？

## 知识地图

- JWT 结构：Header / Payload / Signature
- 签发：`create_access_token` / `create_refresh_token`
- 校验：`decode_token` + HTTPBearer 依赖
- 双令牌：access 短、refresh 长；刷新接口轮换
- 401 的几种来源
- 客户端如何保存与续期

## JWT 结构

```text
Header    {"alg": "HS256", "typ": "JWT"}          —— 算法
Payload   {"sub": "42", "typ": "access", "exp": 1730000000}  —— 声明（Claims）
Signature HMAC-SHA256(base64(header).base64(payload), secret) —— 防篡改
```

- 三段都是 Base64Url，**可解码 ≠ 加密**：Payload 里绝不能放密码、手机号、密钥。
- 签名用的是密钥（HS256 对称）——泄露密钥等于可以伪造任意用户。
- 常见声明：`sub`（用户标识）、`exp`（过期时间）、`iat`（签发时间）、`typ`（这里用来区分 access/refresh）。
- 服务端验签：算法必须固定（不要相信 token 自带的 alg）。

## 签发与校验

```python
# app/security.py
def create_access_token(*, user_id: int, secret: str, algorithm: str, expires_minutes: int) -> str:
    expire_at = datetime.now(timezone.utc) + timedelta(minutes=expires_minutes)
    payload = {"sub": str(user_id), "typ": "access", "exp": expire_at}
    return jwt.encode(payload, secret, algorithm=algorithm)

def create_refresh_token(*, user_id: int, secret: str, algorithm: str, expires_minutes: int) -> str:
    expire_at = datetime.now(timezone.utc) + timedelta(minutes=expires_minutes)
    payload = {"sub": str(user_id), "typ": "refresh", "exp": expire_at}
    return jwt.encode(payload, secret, algorithm=algorithm)

def decode_token(token: str, secret: str, algorithm: str) -> dict:
    return jwt.decode(token, secret, algorithms=[algorithm])     # 过期自动抛
```

- 时间戳用 **UTC**；`exp` 过了 `jwt.decode` 直接报 `ExpiredSignatureError`。
- 两个令牌都用 `sub` 放用户 id（字符串），用 `typ` 区分：**access 不能拿去刷新、refresh 不能直接访问接口**。
- access 默认 30 分钟；refresh 默认 10080 分钟（7 天），可配。

## 依赖：get_current_user

```python
# app/core/auth.py
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

_bearer_scheme = HTTPBearer()          # Swagger 会显示 Authorize 按钮

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
):
    token = credentials.credentials
    try:
        payload = decode_token(token, secret=settings.jwt_secret, algorithm=settings.jwt_algorithm)
    except Exception:
        raise_error(code=401, message="访问令牌无效或已过期")
    if payload.get("typ") != "access":
        raise_error(code=401, message="访问令牌无效或已过期")
    user_id = int(payload.get("sub", 0) or 0)
    user = db.get(User, user_id)
    if not user:
        raise_error(code=401, message="用户不存在或已被删除")
    return user
```

```python
# 用法：需要登录的路由
from app.core.auth import get_current_user

# 单接口
def upload_file(current_user: User = Depends(get_current_user)): ...

# 整组（user_routes 的写法：router = APIRouter(dependencies=[Depends(get_current_user)])）
@router.get("/me")
def me(current_user: User = Depends(get_current_user)):
    return {"id": current_user.id, "username": current_user.username}
```

- `HTTPBearer()` 从 `Authorization: Bearer xxx` 取 token；没带/格式不对直接 403/401。
- 依赖里还查一次用户表：确认用户没有注销/删除（否则「令牌有效但人没了」）。
- 路由级 `dependencies=[Depends(get_current_user)]` 让整个 router 都需要登录，不用每个函数都写。
- 可选的「有 token 就取用户，没有就匿名」：`try_get_current_user`（拆 header，失败返回 None）。

## 登录 / 刷新双令牌

```text
POST /auth/login {username, password}
   → 校验密码（401 用户名或密码错误）
   → 返回 {access_token, refresh_token, token_type:"bearer", expires_in: 1800}

POST /auth/refresh {"refresh_token": "..."}
   → decode → typ == "refresh" → 查用户
   → 返回新的 access_token + 新的 refresh_token（都续期）
```

- `expires_in` 是 **access** 的剩余秒数（分钟 × 60）；前端据此提前刷新。
- 刷新时**同时签发新的 refresh**（令牌轮换）：旧的 refresh 如果被偷，有效期也不会特别长。
- 仅凭 refresh 不能访问业务接口；它只能换新的 access。
- 前端流程：access 过期 → 调 refresh → 拿新 access 重试；refresh 也过期 → 跳登录页。

## 401 的几种来源

| 场景 | 结果 |
| --- | --- |
| 没带 `Authorization` / 不是 Bearer | 401/403（HTTPBearer 抛出） |
| token 签名不对 / 过期 | 401 访问令牌无效或已过期 |
| 拿 refresh 当 access 用 | 401（`typ` 不是 access） |
| sub 对应用户已删除 | 401 用户不存在或已被删除 |

## 常见误区

- **把 JWT 当加密**：payload 只是 base64；放敏感信息等于公开。
- **密钥写死在代码 / 提交进仓库**：必须来自环境变量；泄露要立刻轮换。
- **不设 `exp` 或有效期极长**：令牌一旦泄露永久有效。
- **不校验 `typ`**：refresh 能被当 access 用。
- **把 token 放 URL**：会被浏览器历史、代理日志记录；放 header。
- **前端 localStorage 存 token**：XSS 可读；更安全的是 httpOnly Cookie（配合 CSRF 防护）。
- **JWT 无状态 = 无法立即吊销**：要登出即失效需黑名单/版本号/短有效期；短 access + 轮换的 refresh 是折中。

## 自测（带答案）

1. **JWT 的三段是什么？哪一段被签名保护？** Header、Payload、Signature；签名覆盖前两段，改一个字节就验不过。
2. **HS256 用什么做签名？** 服务端共享密钥 secret，对称算法。
3. **access 和 refresh 的区别？** access 短（默认 30 分钟）用来访问接口；refresh 长（7 天）只能拿来换新 access。
4. **为什么刷新时同时发新的 refresh？** 令牌轮换：减少旧 refresh 被长期利用的风险。
5. **JWT 存 localStorage 的隐患？** XSS 能读走；存 httpOnly cookie 更稳（但要处理 CSRF）。

## 面试题

- Q：Session 和 JWT 的区别？ A：Session 在服务端存状态、可随时失效；JWT 无状态、验签即可，利于横向扩展但难以即时吊销。
- Q：JWT 怎么续期？ A：短期 access + 长期 refresh；access 过期用 refresh 换新的，refresh 失效则重新登录。
- Q：JWT 会被伪造吗？ A：不知道密钥就算不出有效签名；但算法混淆、弱密钥、无过期设置都是真实漏洞。
