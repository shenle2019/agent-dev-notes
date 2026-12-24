# ORM 与 Alembic：把表结构写成代码

## 一句话说清

ORM 把**表映射成类、行映射成对象、字段映射成属性**；表结构变更不靠手动改库，而是由 Alembic 生成**迁移脚本**并执行，使数据库结构和代码模型始终对得上。

## 要解决的问题

1. 不想手写 SQL 建表，Python 里怎么描述表结构？
2. 数据库连接与会话（Session）在 FastAPI 里怎么管？
3. 改了模型字段，怎么安全地同步到数据库、还能回滚？
4. `alembic revision --autogenerate` 为什么有时候生成空迁移？

## 知识地图

- SQLAlchemy ORM：`Base` / `Mapped` / `mapped_column`
- 约束与索引：`primary_key`、`unique`、`index`、`nullable`、`default`
- `engine` / `SessionLocal` / `get_db` 依赖
- 建表的两条路：`create_all` vs Alembic
- Alembic 四步与常见坑

## 一个模型

```python
# app/db/models.py
import time
from sqlalchemy import BigInteger, String
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base

def _unix_ts() -> int:
    return int(time.time())

class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(20), unique=True, index=True, nullable=False)
    password: Mapped[str] = mapped_column(String(255), nullable=False)   # 只存哈希
    avatar: Mapped[str | None] = mapped_column(String(255), nullable=True)
    create_time: Mapped[int] = mapped_column(BigInteger, nullable=False, default=_unix_ts)
```

对应关系：

| 数据库 | ORM |
| --- | --- |
| 表 `users` | 类 `User`，`__tablename__` |
| 一行记录 | 一个 `User` 实例 |
| 列 | `mapped_column(...)` 属性 |
| 主键/唯一/索引 | `primary_key` / `unique` / `index` |

- `default=_unix_ts` 是**Python 端默认值**（插入时由 ORM 填）；`server_default` 才是数据库端默认。
- 建表规范：主键必有；类型按实际（短字符串用 `String(n)`）；能约束的在数据库层写（`unique`、`nullable=False`）；常查列加 `index=True`。
- 密码列只存哈希：`String(255)` 足够放 bcrypt 的结果（60 字符左右）。

## 连接与会话

```python
# app/db/database.py
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

engine = create_engine(settings.mysql_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, class_=Session)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

- 连接串：`mysql+pymysql://user:pwd@host:3306/dbname?charset=utf8mb4`（驱动 `pymysql`）。
- `pool_pre_ping=True`：从连接池取连接前先探活，避免 MySQL 空闲断连后第一个请求报错。
- `autocommit=False`：由业务层显式 `commit()`，事务边界清楚；`autoflush=False`：避免查询时被动 flush。
- `get_db` 是生成器依赖：每个请求一个新 Session，结束必然 `close()`。

## 建表：两条路

| 方式 | 写法 | 适用 |
| --- | --- | --- |
| `Base.metadata.create_all(engine)` | 启动时自动建表 | 只建「已有的表」、**不处理字段变更** |
| Alembic 迁移 | `alembic upgrade head` | 正式：可版本化、可回滚、能进 Git |

- 很多项目开发初期用 `create_all`，生产前切到 Alembic；两者混用时要清楚「create_all 不会改已存在的表」。

## Alembic 四步

```bash
alembic init alembic                 # 1) 生成迁移目录与 alembic.ini
# 2) 在 alembic/env.py 里：设置数据库 URL、import 所有 models、target_metadata = Base.metadata
alembic revision --autogenerate -m "add users table"   # 3) 对比模型与库，生成迁移脚本
alembic upgrade head                                  # 4) 执行
```

- `alembic.ini` 里设置 `sqlalchemy.url`——**或者**在 `env.py` 用 `settings.mysql_url`，避免密码写进 ini。
- `env.py` 必须 `import app.db.models`（所有模型），否则 `target_metadata` 是空的，生成空迁移。
- `--autogenerate` 本质是「对比元数据和真实库」，所以要先连上正确数据库。
- 改完模型不要直接手改库；生成迁移、看一遍脚本、再 `upgrade head`。

## 常见坑

- **`--autogenerate` 生成空文件**：没 import 模型；或者连到了别的库。
- **连接串写错**：驱动名（`mysql+pymysql`）、端口、库名、`charset=utf8mb4`。
- **`create_time` 写成 `create_time()`**：在模型里写成函数调用，会把「当前值」当默认值。
- **用 Navicat 看错库**：改了 A 库，服务连 B 库。
- **改了模型却不迁移**：本地有数据、线上 500（列不存在）。
- **把数据库密码提交进 `alembic.ini`**：应走环境变量。

## 自测（带答案）

1. **`Mapped[int]` + `mapped_column(primary_key=True)` 的意义？** SQLAlchemy 2.x 的类型化写法：类型注解与列定义一起表达，`primary_key=True` 是主键自增。
2. **`default` 与 `server_default` 的区别？** `default` 在 Python/ORM 侧插入时生效；`server_default` 是数据库 DDL 里的默认值。
3. **`get_db` 为什么用 `yield`？** 让 FastAPI 在请求开始时创建 Session、请求结束（含异常）时在 `finally` 里关闭。
4. **Alembic 生成空迁移的三个常见原因？** 模型没被 import 进 `target_metadata`、连接串指向错误数据库、模型与库其实一致。
5. **为什么生产不直接用 `create_all`？** 它只建不存在的表，不会改列；没有版本记录，不能回滚。

## 面试题

- Q：ORM 的优缺点？ A：优点是把表映射成对象、减少 SQL 样板、跨数据库方言；缺点是复杂查询性能不直观，需要对 N+1、懒加载保持警觉。
- Q：怎么管理数据库版本？ A：Alembic：模型改完 `autogenerate` 出脚本，评审后 `upgrade head`；每次迁移对应一次提交。
- Q：`create_all` 和迁移能不能都用？ A：可以，但要清楚 `create_all` 不处理已有表变更；通常开发期用它快速起步，后续交给迁移。
