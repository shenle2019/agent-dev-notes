# 提示词工程化：模板、版本与变量注入

把提示词当成「软代码」来管：拆分 → 三段式模板 → 版本表 → 公共模板与缓存 → 画像注入 → 验收。

## 篇目

| # | 篇 | 一句话 |
| --- | --- | --- |
| 01 | [为什么提示词要工程化管理](01-why-prompt-management.md) | 硬编码、大一统、无版本，三种土法各死在哪 |
| 02 | [高价值提示词的行为准则](02-behavior-guidelines.md) | 稳 > 快：先思考、简单优先、手术式修改、目标驱动闭环 |
| 03 | [按场景拆分提示词](03-scene-splitting.md) | 一个智能体，一份专属模板；8 个智能体怎么映射 |
| 04 | [三段式模板](04-three-part-template.md) | 开篇定规矩、中部填变量、结尾兜底，通用片段抽公共 |
| 05 | [版本控制：prompt_templates 表](05-version-table.md) | 一行一版，version 只增不覆，is_active 唯一生效 |
| 06 | [公共模板与 Redis 缓存](06-public-template-and-redis.md) | 公共+私有拼接、hash 预热、回源，以及一个 scene 对不上的坑 |
| 07 | [版本回滚](07-rollback.md) | 一条 template_id 翻 is_active，再重建缓存 |
| 08 | [变量注入](08-variable-injection.md) | 画像表、三层处理：验证 → 转换 → 填充 |
| 09 | [个性化提示词怎么接到聊天链路](09-personalized-prompt-delivery.md) | 带 agent 才查模板；花括号转义、记忆合并、RAG 规则 |
| 10 | [工程验收](10-acceptance.md) | 改版、切换、回滚、降级：11 条验收清单 |
| 11 | [总结](11-summary.md) | 四层架构、四大问题四大解法、速查表 |

## 读法

- 01 → 02：为什么要管，以及「好提示词」的准则。
- 03 → 04：怎么拆（一个智能体一份）和怎么写（三段式）。
- 05 → 06 → 07：存表 → 缓存 → 回滚，这一套治理能力。
- 08 → 09：画像注入的写法，以及在聊天链路里怎么生效。
- 10 → 11：验收清单与全章总结。

## 主线

```
为什么要管（痛点）
   → 行为准则（稳 > 快）
   → 拆场景（一个 Agent 一份模板）
   → 三段式模板
   → prompt_templates（版本 / is_active）
   → 公共模板 + Redis
   → 回滚
   → user_profiles 画像注入
   → 聊天链路（build_personalized_prompt → build_stream_chain_context）
   → 验收
```
