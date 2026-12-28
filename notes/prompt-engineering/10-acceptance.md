# 提示词工程验收：改版、切换、回滚怎么验才算通过

## 一句话说清

验收不是看「提示词写得挺好看」，而是按版本管理、变量注入、公共模板、缓存刷新、回滚这几条硬流程逐项跑通，并且每一步都有据可查。

## 要解决的问题

1. 一份新提示词上线前，验什么？
2. 怎么验「版本切换」和「回滚」真的生效？
3. 缓存和数据库两张皮，怎么确认没读到旧的？
4. 哪些边界情况必须测（不存在、无画像、Redis 挂了）？
5. 验收通过的标准是什么？

## 知识地图

```
全流程工程验收闭环
  ├─ ① 落库与版本：新版本一行、version=max+1、is_active 唯一
  ├─ ② 读取：GET /prompt/templates/{agent}/{scene} 按 version 降序
  ├─ ③ 缓存：启动预热 → prompt:templates:active 的 field 数 = 生效行数
  ├─ ④ 拼接：公共 + 私有（公共在前）
  ├─ ⑤ 注入：画像字段替换、空值「未指定」、无剩余 {占位符}
  ├─ ⑥ 回滚：POST /prompt/rollback → is_active 翻转 → 缓存重建
  └─ ⑦ 降级：Redis 不可用 → 查库仍可用；template_id 不存在 → 404
```

## 核心概念

- **可回溯**：每个版本都有行、有说明、有生效状态。
- **可恢复**：回滚一条 template_id 把生效切回旧版。
- **可观测**：启动日志打印 Redis 状态；每次生成个性化提示词打印长度与原文（`prompt_logger`）。
- **双层一致**：数据库（真源）与 Redis（快照）必须同步重建。

## 流程与对比

**验收清单（对着真实代码逐条对）：**

| # | 验什么 | 怎么验（代码 / 接口） | 通过标准 |
| --- | --- | --- | --- |
| 1 | 新版本只增不覆 | 查 `prompt_templates` 同组行 | 新行 version=旧 max+1，旧行仍在 |
| 2 | 同组唯一生效 | 查 `is_active=1` 的行 | (agent_name, scene) 组内只有一条 |
| 3 | 版本列表 | `GET /prompt/templates/{agent}/{scene}` | 返回 `versions`，按 `version` 降序 |
| 4 | 智能体配置 | `GET /prompt/config/agents` | 返回 `AGENT_CONFIG` 8 条 |
| 5 | 启动预热 | `main.py` lifespan → `load_all_effective_to_redis` | 日志「Redis 已连接，使用缓存」；hash field 数 = 生效模板数 |
| 6 | 模板拼接 | `get_full_prompt(agent, scene, db)` | 公共 + `\n---\n` + 私有（注意第 06 篇说的 scene 坑） |
| 7 | 变量注入 | `build_personalized_prompt(db, user_id, agent, scene)` | 无残留 `{target_job}` 等占位符；空值出现「未指定」 |
| 8 | 回滚 | `POST /prompt/rollback {"template_id": …}` | `code:0, message:"回滚成功"`；is_active 翻转；缓存重建 |
| 9 | 回滚不存在的 id | 传一个不存在的 template_id | 404「模板不存在」 |
| 10 | Redis 不可用 | 停 Redis 再启动 | 日志「Redis 不可用，将使用数据库查询」；读取仍可用 |
| 11 | 花括号安全 | 提示词含 JSON 示例的模板走 `build_stream_chain_context` | 不抛 KeyError，JSON 原样出现在 system 消息里 |

**真实接口（`prompt_routes.py`，前缀 `/prompt`）：**

- `GET /prompt/templates/{agent_name}/{scene}`——版本列表（无数据时 `data: null`，`message: "未找到模板"`）；
- `POST /prompt/rollback`，body `{"template_id": int}`——回滚；
- `GET /prompt/config/agents`——`AGENT_CONFIG`。

**写新版本的路径**：路由里**没有**新增/发布接口。新版本 = 往 `prompt_templates` 插一行（或由种子 SQL 写入），然后把同组旧的 `is_active` 置 0。

**读代码时发现、验收时值得标出的三处缺口：**

1. **公共模板 scene 对不上**（见第 06 篇）——种子公共模板 scene=`common`，`get_full_prompt` 查的是 `__common__:{智能体场景}`；按这份代码公共段取不到，需要实测确认后再修一处。
2. **「运行日志留存」尚未落库**：`prompt_logger.py` 只有 `print`，没有日志表、也没有 `session_id` 字段；架构里的「全量记录调用参数与结果」在代码里还没兑现。
3. **公共回源不过滤 template_type**：只按 `agent_name IS NULL` + `scene` + `is_active` 查，`template_type=2` 只是个标记，未参与筛选。

## 常见误区

- **只验正向（v1→v2）不验回退**：回滚才是这套体系最值钱的能力，必须跑一遍。
- **只看数据库不看缓存**：改完 is_active 忘了刷新 Redis，服务读到的还是旧版。
- **认为「有 version 列就是版本控制」**：还要有 is_active、description、回滚动作与缓存同步。
- **只塞正常画像不测空值**：画像为 None / 字段为空时会不会注入字符串「None」？要测。
- **以为模板写好就完了**：没有验收清单（版本、缓存、注入、回滚、降级）就不算交付。

## 自测（带答案）

1. 一次完整验收要覆盖哪七件事？
   答：落库版本、版本列表读取、缓存预热、公共+私有拼接、变量注入、回滚、降级与异常路径。
2. 怎么确认新版本生效而不是读到缓存旧值？
   答：看 is_active 是否翻转 + 调用 `load_all_effective_to_redis` 后 Redis hash 的字段值是否为新版内容；再调一次 `get_template_by_agent_scene` 核对。
3. 回滚不存在的 template_id 会得到什么？
   答：manager 返回 False，路由抛 404「模板不存在」。
4. Redis 停掉后系统还能用吗？
   答：能。初始化 ping 失败 → use_redis=False，后续读取直接查数据库。
5. 读代码发现哪三处缺口？
   答：公共模板 scene 与读取 key 不一致；提示词日志只有 print 不落库；公共回源没过滤 template_type。

## 面试题

1. **提示词管理系统怎么验收？**
   答：按「版本落库唯一生效 → 接口能查版本 → 启动预热进缓存 → 拼接公共私有 → 画像注入 → 回滚切回旧版并刷新缓存 → 异常/降级路径」逐条走，每条有明确输入输出标准。
2. **你怎么验证「回滚」真的回了旧版？**
   答：回滚前后各调一次版本列表看 is_active 翻转；再取生效模板（或 `get_full_prompt`）比对内容等于旧版文本；并确认 Redis 里该 field 的内容也变回旧版。
3. **上线一个新提示词版本，你的检查步骤？**
   答：新版本插入（is_active=0）→ 切换生效位 → 预热缓存 → 跑回归样本看输出 → 达标则保留；不达标先用 template_id 回滚到旧版，再刷新缓存。
