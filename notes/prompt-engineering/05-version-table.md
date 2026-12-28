# 提示词版本控制：prompt_templates 表怎么设计

## 一句话说清

把每个智能体每个场景的每一个版本存成一行：整数自增 `version` 作唯一标识、`description` 记变更说明、`is_active` 只让同组的一行生效、`template_type` 区分私有与公共。

## 要解决的问题

1. 提示词写在代码里改坏了，能不能不回滚代码？
2. 多个智能体、多个场景的版本号怎么编才不打架？
3. 同一智能体改了好几版，怎么标记「当前用哪版」？
4. 公共模板和私有模板在表里怎么区分？
5. 版本号只是数字，那「这一版改了什么」记在哪？

## 知识地图

```
prompt_templates（一行 = 一个版本）
  ├─ 归属：agent_name（公共模板为 NULL） · scene · template_type
  ├─ 内容：template_content · variables（JSON 数组）
  ├─ 版本：version（整数自增） · is_active（0/1） · description（变更说明）
  └─ 审计：created_at
        ↓
三条规则
  ├─ 版本只增不覆：改内容 = 插新行，旧行不动
  ├─ 同一 (agent_name, scene) 只能有一条 is_active=1
  └─ 版本号按 (agent_name, scene) 独立自增：get_next_version
        ↓
对外怎么查：GET /prompt/templates/{agent_name}/{scene}
```

## 核心概念

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | INT | 模板 ID（主键） |
| agent_name | VARCHAR(64) NULL | 智能体名；**公共模板该字段为空** |
| scene | VARCHAR(64) | 业务场景 |
| template_type | TINYINT | 1=私有，2=公共 |
| name | VARCHAR(128) | 模板名称（如「面试主考官 Agent v3」） |
| description | VARCHAR(255) | 版本变更说明（如「升级：重构出题逻辑」） |
| template_content | MEDIUMTEXT | 提示词正文（含变量占位） |
| variables | VARCHAR(512) | 模板变量 JSON 列表，如 `["target_job","weak_topics"]` |
| version | INT | 版本号，整数自增 |
| is_active | TINYINT | 是否生效：1 是 / 0 否 |
| created_at | BIGINT | 创建时间（Unix 秒） |

**版本号规则**：整数自增（1, 2, 3…），每个「智能体 + 场景」独立编号；版本号本身只作唯一标识与排序，**改动内容写在 description 里**。版本只增不覆（旧版本行保留）。

**生效规则**：同一 (agent_name, scene) 下，只应有一条 `is_active=1`。

## 流程与对比

**新增一版 = 一次 insert，而不是 update：**

```
v1 行： content="…初版…"   version=1  is_active=0   （被新版本替换后置 0）
v2 行： content="…增强…"   version=2  is_active=1   （当前生效）
v3 行： content="…又改…"   version=3  is_active=1   （v2 需一起置 0）
```

**真实种子数据（`prompt_templates.sql`，21 行 / 9 条 is_active=1）：**

| 场景 scene | agent_name | 现存版本 | 当前生效 |
| --- | --- | --- | --- |
| common | NULL（公共） | v1、v2、v3 | **v3**（id=81） |
| workflow | flow_controller | v1、v2 | v2（id=68） |
| resume | resume_parser | v1、v2 | v2（id=70） |
| quiz | quiz_generate_workflow | v1、v2、v4 | **v4**（id=85） |
| interview | interview_host | v1、v2、v3 | **v3**（id=82） |
| evaluation | interview_evaluator | v1、v2 | v2（id=76） |
| study | difficulty_learner | v1、v2 | v2（id=78） |
| note | note_archiver | v1、v2 | v2（id=80） |
| quiz_evaluation | learning_evaluator | v2、v3 | **v3**（id=87） |

> 注意两处：`quiz` 没有 v3（跳到 v4）；`quiz_evaluation` 从 v2 起步。版本号只保证自增与排序，不保证连续。

**取下一版号**（`prompt_template_manager.get_next_version(db, agent_name, scene)`）：在 `scene` 相同的行里，再按 `agent_name` 过滤（为空则 `is_(None)`），取 `max(version)` 再 +1。

## 常见误区

- **直接 UPDATE 内容**：旧版本被覆盖 → 想回滚时已经没得回。应该是插新行、旧行留档。
- **拿 is_active 当删除用**：它只是「是否生效」的状态位，所有旧版本都留着。
- **版本号全局自增**：每个 (agent_name, scene) 各自从 1 起，不能全表一个计数器。
- **只存正文不存 variables**：占位符声明没了，校验与注入都不知道该有哪些变量。
- **以为同一组可以多条 active**：多条 active 时 `.first()` 拿哪条不确定，行为就随机了。
- **以为有接口可以写新版本**：真实路由只有「查版本列表、回滚、查智能体配置」——新版本目前靠 SQL / 种子写入。

## 自测（带答案）

1. prompt_templates 里「公共模板」靠哪些字段区分？
   答：`agent_name` 为 NULL、`template_type=2`。
2. 版本号怎么编？改动说明写在哪？
   答：每个（agent_name, scene）独立整数自增；改动说明写在 `description` 字段，版本号只作标识与排序。
3. 「唯一生效」靠哪个字段？规则是什么？
   答：`is_active`（1 生效 / 0 否）；同一 (agent_name, scene) 下只能有一条 is_active=1。
4. 新版本来的时候，旧版本行怎么处理？
   答：旧行留着（把 is_active 置 0），新行插成 max(version)+1 并置 1。

## 面试题

1. **提示词版本表怎么设计？**
   答：一行一个版本：归属（agent_name / scene / template_type）、内容（template_content / variables）、版本（version / is_active / description）、时间。版本只增不覆，同一组只让一条生效，回滚就是翻 is_active。
2. **为什么版本要按（智能体 + 场景）独立编号？**
   答：每个智能体独立迭代，各数字段只对自己的历史有意义；全局混编没法直观看出某智能体改到第几版。
3. **版本号多了以后，怎么知道每一版改了什么？**
   答：靠 description 记录每次变更说明；version 只做排序标识，不承载语义。
