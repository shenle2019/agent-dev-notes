# 健康检查与冒烟测试：上线前的两条底线

## 一句话说清

**健康检查**分「存活（liveness）」和「就绪（readiness）」：前者只看进程还在不在，后者还要看数据库这种关键依赖连不连得上；**冒烟测试**用 pytest + httpx 在进程内把最关键的路打一遍，十秒内告诉你「还能不能启动、核心链路通不通」。

## 要解决的问题

1. 负载均衡 / 容器编排怎么知道这个实例能不能接流量？
2. 数据库断了，健康检查应该报什么？状态码给多少？
3. 没有真实端口也能测接口吗？
4. 冒烟测试和单元测试、接口自动化测试有什么区别？

## 知识地图

- `/health/live`（存活）与 `/health/ready`（就绪）
- 就绪检查要检查什么：`SELECT 1`
- 失败时 **503**，不是 500
- pytest + httpx `ASGITransport`：不起服务也能打接口
- 冒烟用例选什么：健康、文档、核心读、核心写+删

## 两个健康检查

```python
@app.get("/health/live", summary="服务存活检查", tags=["stability"])
def health_live() -> dict[str, str]:
    return {"status": "healthy", "service": "running"}

@app.get("/health/ready", summary="服务就绪检查", tags=["stability"])
def health_ready(db: Session = Depends(get_db)) -> dict[str, object]:
    result = {"status": "healthy", "details": {"service": "running", "database": "connected"}}
    try:
        db.execute(text("SELECT 1"))
        return result
    except Exception:
        result["status"] = "unhealthy"
        result["details"] = {"service": "running", "database": "disconnected"}
        return JSONResponse(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, content=result)
```

| 检查 | 回答的问题 | 依赖 | 失败应做 |
| --- | --- | --- | --- |
| `/health/live` | 进程还活着吗？ | 无 | 重启容器 / 摘流量 |
| `/health/ready` | 能接业务流量了吗？ | 数据库（+ 缓存等） | 暂不接流量，等恢复 |

- `ready` 用 `SELECT 1` 探数据库，比 `ping` 更真实：连接池、认证、网络都走一遍。
- 失败返回 503（Service Unavailable），不是 500；编排系统认 503 会把实例摘掉。
- 两个路径分开，是因为「进程活着但数据库断」和「进程死了」要采取不同动作。

## 冒烟测试：不起服务也能打

```python
import pytest
from httpx import ASGITransport, AsyncClient
from app.main import app

@pytest.fixture
async def async_client() -> AsyncClient:
    transport = ASGITransport(app=app)          # 进程内 ASGI 调用
    async with AsyncClient(transport=transport, base_url="http://test-server") as client:
        yield client

@pytest.mark.anyio
async def test_health_ready(async_client: AsyncClient) -> None:
    response = await async_client.get("/health/ready")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
```

```bash
pytest tests/test_smoke.py -v
```

- `ASGITransport` 直接把请求交给 ASGI app，**不用 uvicorn、不用占端口**。
- 异步用例用 `pytest.mark.anyio`（或 `pytest-asyncio`），`AsyncClient` 配 `await`。
- 依赖真实库的用例（注册、上传）要先准备好 MySQL / Redis / MinIO；测试数据用随机后缀保证可重复跑。
- 冒烟用例控制在 **10 秒内**：慢的、需要外部网络的、需要人工的都不属于冒烟。

## 一个项目的冒烟清单（真实用例）

| 用例 | 打什么 | 断言 |
| --- | --- | --- |
| `test_health_ready` | `GET /health/ready` | 200 且 `status == "healthy"` |
| `test_docs_accessible` | `GET /docs` | 200 |
| `test_users_list_api` | `GET /users` | 200 |
| `test_user_crud_apis` | 创建 → 详情 → 更新 | 201 / 200 / 字段一致 |
| `test_upload_file_api` | 注册 → 登录 → 上传 | 201，`resource_type`、`storage_scene` 正确 |

- **随机后缀**（`uuid4().hex[:8]`）给用户名，避免二次运行撞唯一约束。
- 写用例时响应字段的路径要和真实返回结构一致：项目统一外壳是 `{code, message, data}`，取数据要去 `data` 里拿；读测试代码时留意别照抄「扁平化」的旧写法。
- 冒烟通过 ≠ 功能全对；它只回答「还活着、关键路径没断」。

## 冒烟 vs 单元 vs 接口自动化

| 类型 | 范围 | 速度 | 运行时机 |
| --- | --- | --- | --- |
| 单元测试 | 单个函数/类 | 毫秒 | 每次提交 |
| 冒烟测试 | 几个核心端到端接口 | 秒级 | 部署前后 |
| 接口自动化 | 全部接口与业务场景 | 分钟 | 每晚 / 发布流水线 |

## 常见误区

- **健康检查 `/health` 只返回 `{"ok": true}`**：数据库断了也说健康，负载均衡继续打流量。
- **健康检查里做重活**（全表统计、外部调用）：探针超时后实例被误杀。
- **就绪检查失败返回 500**：应 503。
- **冒烟用例依赖执行顺序**：第一条注册、第二条用它登录，单独跑第二条就失败；每条自备数据。
- **用例里写死用户名**：第二次跑就 409。

## 自测（带答案）

1. **liveness 和 readiness 的区别？** liveness 只证明进程响应；readiness 还证明能对外服务（依赖可用）。
2. **就绪检查失败返回什么状态码？** 503 Service Unavailable。
3. **为什么用 `ASGITransport`？** 不需要启动服务、不占端口、速度快，适合 CI 冒烟。
4. **冒烟用例里为什么用随机后缀？** 避免重复运行数据冲突（用户名唯一约束等）。
5. **`/health/ready` 里为什么用 `SELECT 1`？** 以最小代价验证数据库连接真的可用。

## 面试题

- Q：线上服务为什么要做健康检查？ A：编排与负载均衡靠它决定是否发流量、是否重启实例；也用于发布后自动判断成功与否。
- Q：健康检查接口应不应该鉴权？ A：通常不鉴权（探针要能访问），但要只暴露最少信息，且不要能触发昂贵操作。
- Q：冒烟测试通过是否代表可以上线？ A：不。它是准入最低门槛，还需要单元测试、接口自动化与人工验收。
