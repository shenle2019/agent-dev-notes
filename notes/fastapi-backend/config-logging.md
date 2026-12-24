# 配置与日志：环境分层，日志分级

## 一句话说清

**配置**按 `.env.{环境}` 文件 + 操作系统环境变量分层加载，合成一个不可变的 `Settings` 单例；**日志**用 Loguru 按环境切级别、分控制台/主文件/错误文件，带轮转与保留期。

## 要解决的问题

1. 数据库密码、JWT 密钥、模型 API Key 放哪？怎么做到不同环境不一样？
2. 配置在什么时候校验？缺了关键项是启动就炸，还是用到了才炸？
3. 环境变量和 `.env` 文件同时存在，谁优先？
4. 日志怎么写、写到哪里、多久清一次？生产为什么不能开 DEBUG？

## 知识地图

- 分层配置：`.env.development` / `.env.production`
- `APP_ENV` 选环境，`os.environ` 覆盖文件
- `Settings` 冻结 dataclass + `from_env()` 启动即校验
- Loguru：level、sink、format、rotation、retention、compression
- 开发环境 vs 生产环境的日志策略

## 环境分层怎么选

```text
.env.development     # 开发：本地数据库、DEBUG 日志
.env.production      # 生产：线上数据库、WARNING 日志（不入库）
.env.example         # 模板：只有键和占位值
```

```python
# app/core/settings.py
def _normalize_app_env(raw_env: str | None) -> str:
    env = (raw_env or "").strip().lower()
    if env in {"prod", "production"}:
        return "production"
    return "development"

def _load_layered_env() -> tuple[str, dict[str, Any]]:
    app_env = _normalize_app_env(os.getenv("APP_ENV", "development"))
    root = _project_root()
    env_values = dotenv_values(root / f".env.{app_env}")
    merged = {**env_values, **os.environ}      # 环境变量覆盖文件
    return app_env, merged
```

- 未设置 `APP_ENV` 默认 `development`；`prod`、`production` 都归到 `production`。
- 合并顺序：**先文件，后 `os.environ`** → 在服务器上临时改一个变量不用改文件。
- `.env.production` 永远 .gitignore；仓库里只留 `.env.example`。

## Settings：启动即校验

```python
@dataclass(frozen=True)
class Settings:
    app_env: str
    mysql_url: str
    jwt_secret: str
    jwt_algorithm: str
    jwt_access_expire_minutes: int
    jwt_refresh_expire_minutes: int
    minio_endpoint: str
    minio_access_key: str
    minio_secret_key: str
    minio_bucket: str
    ...
```

```python
@staticmethod
def from_env() -> "Settings":
    app_env, values = _load_layered_env()
    mysql_url = str(values.get("MYSQL_URL", "")).strip()
    if not mysql_url:
        raise RuntimeError("Environment variable MYSQL_URL is required")
    jwt_secret = str(values.get("JWT_SECRET", "")).strip()
    if not jwt_secret:
        raise RuntimeError("Environment variable JWT_SECRET is required")
    ...
    return Settings(...)

settings = Settings.from_env()      # 进程级单例，import 时加载
```

- **必填项缺了 → import 阶段就抛 `RuntimeError`**，比跑到第一个请求才报错好找得多。
- 可选（可空）项：模型 Key 允许为空（真正调用才失败）；MinIO 有默认值但整体不完整会报错。
- 类型转换都在 `from_env`：`int(values.get("JWT_ACCESS_EXPIRE_MINUTES", 30))` 等。
- `frozen=True`：防止运行中被误改。
- 默认值：`jwt_algorithm="HS256"`、access 30 分钟、refresh 10080 分钟（7 天）。

## 配置项清单（主要）

| 组 | 典型变量 |
| --- | --- |
| 环境 | `APP_ENV` |
| 数据库 | `MYSQL_URL` |
| JWT | `JWT_SECRET`、`JWT_ALGORITHM`、`JWT_ACCESS_EXPIRE_MINUTES`、`JWT_REFRESH_EXPIRE_MINUTES` |
| 对象存储 | `MINIO_ENDPOINT`、`MINIO_ACCESS_KEY`、`MINIO_SECRET_KEY`、`MINIO_BUCKET`、`MINIO_SECURE` |
| 大模型 | `DEEPSEEK_API_KEY`、`DEEPSEEK_BASE_URL`、`DEEPSEEK_MODEL`、`DEEPSEEK_TEMPERATURE`、`DEEPSEEK_MAX_TOKENS` |
| 向量/缓存 | `REDIS_HOST/PORT/DB/PASSWORD`、`QDRANT_HOST/PORT` |
| 其他 | `DASHSCOPE_API_KEY`、`VOLC_ACCESS_KEY/SECRET_KEY`、`INSTANT_MEMORY_MAX_CHARS` |

- 凡是带 `KEY`/`SECRET`/`PASSWORD` 的都不入库；README 只写「复制 `.env.example`」。
- 把真实密钥误提交后，仅删文件没有用——**要轮换密钥**。

## 日志：Loguru

```python
# app/core/logging_config.py
logger.remove()                               # 先清掉默认 handler
logger.add(sys.stderr, level=console_level, format="<green>{time:...}</green> | {level} | {name}:{function}:{line} - {message}")
logger.add("logs/app.log", level=main_file_level, rotation="10 MB", retention="7 days", compression="zip")
logger.add("logs/app_errors.log", level=error_file_level, rotation="10 MB", retention="30 days", compression="zip")
main_logger = setup_loguru()
```

| 项 | 开发 | 生产 |
| --- | --- | --- |
| 控制台级别 | DEBUG | WARNING |
| 主文件 | WARNING | WARNING |
| 错误文件 | ERROR | ERROR |
| 颜色 | 有 | 无（`colorize=False`） |

- 行格式固定带 `时间 | 级别 | 模块:函数:行号 - 消息`，出问题能直接定位。
- 主日志轮转 10 MB、保留 7 天、zip 压缩；错误日志保留 30 天。
- 请求级上下文（如 request id）用 `logger.contextualize` 或手动放进 message，方便串联一次请求的多条日志。

## 日志该记什么、不该记什么

- 记：请求方法/路径、用户 id、业务错误一点（`main_logger.error(..., exc_info=True)`）、关键动作。
- 不记：密码、token、API Key、身份证、完整请求体里的敏感字段。
- 生产不开 DEBUG：量大、可能带敏感细节；只在排障时临时开。

## 常见误区

- **配置写死在代码里**：换环境要改代码。
- **`.env.production` 被提交**：密钥泄露；`.gitignore` 不能漏。
- **把 `.env.example` 填成真实密钥**：示例文件同样会进仓库。
- **`os.environ` 与文件谁优先搞反**：环境变量本意是运行时覆盖，应优先。
- **只把日志打屏幕**：线上没人盯屏幕，必须落文件/集中收集。

## 自测（带答案）

1. **`APP_ENV=prod` 会加载哪个文件？** 归一到 `production`，加载 `.env.production`。
2. **`.env` 与环境变量同名时谁生效？** `os.environ` 覆盖文件（`{**env_values, **os.environ}`）。
3. **必填配置缺失什么时候报？** `settings = Settings.from_env()` 在 import 时执行，缺失即抛 `RuntimeError`，服务直接起不来。
4. **为什么 `Settings` 用 `frozen=True`？** 常量配置不允许运行中改，避免一处改了影响全局。
5. **日志文件的轮转/保留怎么配？** `rotation="10 MB"`、`retention="7 days"`、`compression="zip"`。

## 面试题

- Q：配置为什么用环境变量而不是写在代码里？ A：同一份代码可部署多环境；敏感信息不进入 Git；运行时可直接改而不需要重新构建。
- Q：启动时校验配置和用到时再校验的区别？ A：启动校验是 fail-fast，问题在最早、最便宜的时候暴露；懒惰校验可能跑到一半请求才炸。
- Q：生产日志级别怎么定？ A：一般 INFO/WARNING 以上；控制器只收错误，避免量太大；错误要带堆栈进独立文件便于追踪。
