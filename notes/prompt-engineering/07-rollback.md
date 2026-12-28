# 版本回滚：一条 template_id 把生效切回去

## 一句话说清

回滚不是删掉新版本，而是把同（agent_name, scene）的所有行 `is_active` 都置 0、把目标版本置 1、提交，再把所有生效模板重新灌一遍 Redis。

## 要解决的问题

1. 线上某次提示词改坏了，怎么秒级回到上一版？
2. 回滚要改哪些数据？哪些不能动？
3. 数据库切了，Redis 里还是新版，怎么办？
4. 回滚接口长什么样、传什么参数？
5. 回滚到一半失败了会怎样？

## 知识地图

```
POST /prompt/rollback { "template_id": 74 }
        ↓
rollback_prompt_version(db, template_id)
  1. 按 id 查出目标版本；不存在 → False
  2. 定位同组：scene 相等 + agent_name 相等（公共用 IS NULL）
  3. 同组所有行 is_active = 0
  4. 目标行 is_active = 1
  5. db.commit()
  6. 若启用 Redis → load_all_effective_to_redis(db)  重建 hash
        ↓
返回 true → { code: 0, message: "回滚成功" }
```

## 核心概念

- **回滚 = 翻状态位**：不是删除，也不是修改 `template_content`；旧行一直都在。
- **同组**：`scene` 相同，且 `agent_name` 相同（公共模板走 `agent_name IS NULL` 分支）。
- **目标**：`template_id` 指向「要回到的那一版」的行，不是「要撤掉的版本」。
- **缓存刷新**：回滚后必须重新加载 `prompt:templates:active`，否则服务读到的仍是旧缓存。
- **接口**：回滚请求体只有 `template_id` 一个字段。

## 流程与对比

**回滚前后的表（以 `interview_host` / scene=`interview` 为例）：**

| id | version | 内容 | 回滚前 is_active | 回滚到 v2 后 |
| --- | --- | --- | --- | --- |
| 73 | v1 | 初版 | 0 | 0 |
| 74 | v2 | 资深面试官版 | 0 | **1** |
| 82 | v3 | 新版 | **1** | 0 |

调用：`POST /prompt/rollback`，body `{"template_id": 74}`。成功返回 `code: 0, message: "回滚成功"`。
如果 `template_id` 不存在 → `rollback_prompt_version` 返回 `False` → 路由返回 404「模板不存在」。

**三个提示词管理接口（`prompt_routes.py`）：**

| 方法 | 路径 | 作用 |
| --- | --- | --- |
| GET | `/prompt/templates/{agent_name}/{scene}` | 取该智能体该场景的全部版本（按 version 降序） |
| POST | `/prompt/rollback` | 传入 `template_id` 回滚 |
| GET | `/prompt/config/agents` | 返回 `AGENT_CONFIG`（agent_name → scene / 中文名） |

注意：**没有「新建 / 发布版本」的接口**——路由只做「查、回滚、查配置」，新版本靠 SQL / 种子数据写入。

**版本列表响应的形状**（`prompt_schemas.py`）：`PromptVersionListResponse{ agent_name, scene, versions: [PromptTemplateResponse…] }`，每条含 `id, agent_name, scene, template_type, name, description, template_content, variables, version, is_active, created_at`。

## 常见误区

- **以为回滚会删掉新版本**：新版本还在表里（只是 is_active=0），后面想再切回来也可以。
- **回滚后没刷 Redis**：数据库对了、缓存没变，线上读到的还是新版内容。
- **target 传「要撤销的那一版」**：传的不是「撤谁」，是「回到谁」。
- **只按 scene 改 is_active**：必须同时按 agent_name 过滤，否则会把同场景其他智能体的生效位也清掉。
- **以为回滚有校验能拦住乱传**：代码只查 id 是否存在，不校验它是否属于某智能体——调错了 id 会回滚到别的模板上。
- **忽略公共模板的同组规则**：公共模板 `agent_name` 为 NULL，同组匹配走 `is_(None)` 分支。

## 自测（带答案）

1. 回滚的核心动作是什么？
   答：同组所有行 is_active 置 0，目标 template_id 行置 1，commit，然后刷新 Redis 缓存。
2. 回滚请求传什么参数？
   答：`{"template_id": <目标版本的模板行 id>}`。
3. 回滚后表里被切掉的那一版还在吗？
   答：在，只是 is_active=0。
4. 回滚后为什么还要 load_all_effective_to_redis？
   答：服务读模板优先走 Redis，缓存不刷新就还是旧版内容。
5. 回滚一个不存在的 template_id 会返回什么？
   答：`rollback_prompt_version` 返回 False → 路由返回 404「模板不存在」。

## 面试题

1. **提示词改坏了，怎么快速回滚？**
   答：每个版本存一行、is_active 控制生效。回滚就是「同组 is_active 全清 0 → 目标版本置 1 → 提交 → 重建缓存」，不需要发版、不需要改内容，秒级切回。
2. **回滚能不能做成删除新版本？为什么？**
   答：不能。删除会丢历史（再也对比不了、也没法切回）；只翻状态位是可逆的，还能保留变更记录（description）。
3. **回滚和缓存怎么保证一致？**
   答：回滚的同一个方法里，commit 之后立即重新执行 `load_all_effective_to_redis`（先 delete 再 hset 全量生效模板），把缓存整体重建为最新状态。
