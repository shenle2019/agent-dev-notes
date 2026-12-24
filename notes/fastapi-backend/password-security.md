# 注册安全：密码哈希、弱口令与限流

## 一句话说清

注册接口要做三件事：**密码只存 bcrypt 哈希（加盐、慢）**、**入库前拦截弱口令**、**对注册/登录按 IP 限流**；顺序是「限流 → 校验用户名唯一 → 校验密码强度 → 哈希 → 入库」。

## 要解决的问题

1. 数据库被拖库，明文密码泄露的代价有多大？该怎么存？
2. 为什么说 MD5/SHA256 不够，bcrypt 慢在哪里、慢有什么用？
3. 「密码 123456」「密码=用户名」怎么在服务端拦住？
4. 别人拿脚本不停注册/撞库怎么办？

## 知识地图

- 密码存储的演进：明文 → 哈希 → 加盐哈希 → 慢哈希（bcrypt）
- bcrypt 的两个要点：自动加盐、可调 cost；72 字节上限
- 强度规则与常见弱口令黑名单
- 限流：固定窗口、按 IP、按接口
- 注册全流程与状态码

## 为什么不能存明文/快哈希

| 方式 | 问题 |
| --- | --- |
| 明文 | 一拖库全暴露；内部人员也能看到 |
| MD5 / SHA-256 | 算得极快，GPU 每秒几十亿次；彩虹表可反查 |
| 加盐快哈希 | 防了彩虹表，仍挡不住暴力枚举 |
| **bcrypt** | 自带随机盐；成本因子（默认约 12 轮）让每次哈希耗时几十毫秒，离线爆破慢几千倍 |

```python
import bcrypt

def hash_password(password: str) -> str:
    password_bytes = password.encode("utf-8")
    if len(password_bytes) > 72:                  # bcrypt 只取前 72 字节
        raise ValueError("密码字节长度不能超过 72")
    return bcrypt.hashpw(password_bytes, bcrypt.gensalt()).decode("utf-8")

def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))
```

- `gensalt()` 每次生成不同的随机盐：同一个密码两次哈希结果不同。
- 校验时不用自己解盐：`checkpw` 从哈希字符串里读出盐和 cost。
- 72 是**字节**不是字符：一个中文 3 字节，24 个汉字就满了；超长要校验拒绝。
- 演算代价正是安全性：登录一次 50ms 可接受，攻击者离线试几百万次就慢到不划算。
- 实际项目里有的直接调 `bcrypt` 库、绕开 passlib（passlib 与新版 bcrypt 存在兼容问题），效果一样。

## 密码强度规则

```python
_COMMON_WEAK_PASSWORDS = {"123456", "password", "qwerty", "111111", "admin", ...}

def validate_password_strength(password: str, username: str | None = None) -> None:
    normalized = password.strip()
    if normalized.lower() in _COMMON_WEAK_PASSWORDS:
        raise ValueError("密码过于常见，请使用更复杂的密码")
    if username and username.lower() in normalized.lower():
        raise ValueError("密码不能包含用户名")
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        raise ValueError("密码必须同时包含字母和数字")
```

| 规则 | 挡住什么 | 实现要点 |
| --- | --- | --- |
| 常见弱口令黑名单 | 123456、password | 小写比较；黑名单可以外挂字典 |
| 不能包含用户名 | 用户名本身当密码 | 大小写不敏感 |
| 至少字母 + 数字 | 纯数字/纯字母 | 两条正则都要命中 |
| 长度 | 太短易猜、太长 bcrypt 截断 | schema 里 `min_length=8, max_length=72` |

- 规则要在 **schema**（格式）和 **service**（业务）两层配合：字段长度由 Pydantic 拦，弱口令由 `validate_password_strength` 判。
- 校验失败抛 `raise_error(code=400, message=str(exc), detail={"field": "password"})`，前端好定位。
- 密码**永远不出现在日志、响应、异常堆栈**里。

## 限流：按接口、按 IP

```python
# core/rate_limit.py（内存固定窗口）
def rate_limit_dep(limit: int, window_seconds: int, key_prefix: str):
    async def dependency(request: Request) -> None:
        forwarded_for = request.headers.get("x-forwarded-for", "")
        client_host = forwarded_for.split(",")[0].strip() or (request.client.host if request.client else "unknown")
        key = f"{key_prefix}:{client_host}"
        now = int(time.time())
        window_start = now - (now % window_seconds)
        with _LOCK:
            last_start, count = _WINDOWS.get(key, (window_start, 0))
            if last_start != window_start:
                last_start, count = window_start, 0
            if count >= limit:
                raise_error(code=429, message="请求过于频繁，请稍后再试",
                            detail={"limit": limit, "window_seconds": window_seconds})
            _WINDOWS[key] = (last_start, count + 1)
    return dependency

# auth_routes.py
register_rate_limit = rate_limit_dep(limit=5, window_seconds=60, key_prefix="auth_register")
login_rate_limit = rate_limit_dep(limit=10, window_seconds=60, key_prefix="auth_login")
refresh_rate_limit = rate_limit_dep(limit=30, window_seconds=60, key_prefix="auth_refresh")

@router.post("/register", dependencies=[Depends(register_rate_limit)])
def register(payload: UserCreateRequest, db: DBSession) -> StandardResponse: ...
```

- 固定窗口：把时间切成 60 秒的桶，桶内计数；跨桶归零，实现简单。
- 维度 = `key_prefix + 客户端 IP`：注册、登录、刷新各算各的；`key_prefix` 防止接口之间互相占额度。
- 用 `threading.Lock` 保证并发下计数准确；超限返回 **429**。
- 局限要清楚：**进程内内存**只在单实例生效，重启清零；多实例部署要用 Redis 计数或网关层限流。
- `X-Forwarded-For` 可被伪造，只应在有可信反向代理时采信，否则取 `request.client.host`。
- 固定窗口的边界效应：窗口切换瞬间可突然通过两倍；要更平滑用滑动窗口/令牌桶。

## 注册全流程

```text
POST /auth/register {username, password}
  1. 限流依赖（每 IP 每分钟 5 次）──超限→ 429
  2. Pydantic 校验字段（长度等）──不合→ 422
  3. UserService.create_user
     3.1 用户名已存在 ──→ 409 {"username": ...}
     3.2 validate_password_strength ──→ 400 {"field": "password"}
     3.3 hash_password（bcrypt，带盐）
     3.4 db.add/commit/refresh
  4. 返回 201 {"code":0,"message":"注册成功","data":{"user":{id, username}}}
```

- 响应里**不含 password 字段**（`UserResponse` 只列安全字段）。
- 登录失败统一回「用户名或密码错误」（401），不要区分「用户不存在」与「密码错误」，防用户名枚举。

## 常见误区

- **自己拼「盐 + MD5」**：不是正规慢哈希，仍可被 GPU 暴力破解。
- **在日志里打密码**（哪怕 DEBUG）：日志也会被收集、外泄。
- **只在 schema 里做长度限制**，不查弱口令。
- **登录接口不限流**：撞库成本几乎为零。
- **把限流当绝对防线**：内存限流只能挡单实例的简单脚本；分布式要 Redis/网关/验证码/风控。

## 自测（带答案）

1. **bcrypt 比 SHA-256 安全在哪？** 自带随机盐 + 可调代价（慢），离线爆破成本高；SHA-256 太快且可被彩虹表。
2. **为什么限制密码最长 72？** bcrypt 只处理前 72 个字节，超出部分会被忽略，用户以为不同其实等价。
3. **`verify_password` 为什么不需要盐参数？** 盐和 cost 已存在哈希字符串中，`checkpw` 自动解析。
4. **限流返回的状态码？** 429 Too Many Requests。
5. **登录失败为什么统一提示？** 避免攻击者枚举用户名是否存在。

## 面试题

- Q：密码应该怎么存？ A：bcrypt/PBKDF2/scrypt/Argon2 等慢哈希 + 每用户随机盐 + 合理成本；绝不存明文或可逆加密。
- Q：注册接口的限流怎么做？ A：按 IP + 接口固定窗口或滑动窗口，超限 429；多实例用 Redis 或网关层。
- Q：为什么登录失败信息要模糊？ A：区分「用户不存在」「密码错」会让攻击者批量确认有效用户名。
