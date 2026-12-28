# 变量注入：同一份模板怎么变成「你的」提示词

## 一句话说清

模板里留 `{target_job}`、`{weak_topics}` 等占位符；运行时读用户画像 → 验证（禁用词、长度截断）→ 格式化（数组拼成「Python、FastAPI」、空值写「未指定」）→ 逐键替换，得到千人千面的最终指令。

## 要解决的问题

1. 一份模板怎么同时适配新人、专家、不同岗位？
2. 用户信息存在哪、有哪些字段？
3. 数组（`["Python","FastAPI"]`）怎么放进文本里？
4. 用户没填信息怎么办？填了恶意内容怎么办？
5. 7 个（真实 8 个）智能体各需要注入哪些占位符？

## 知识地图

```
user_profiles（每个用户一行）
  ├─ target_job · years_experience · target_level
  ├─ target_skills（JSON 数组）· weak_topics（JSON 数组）
  └─ learning_goal · learning_style · interview_focus · long_term_summary
        ↓  UserProfileService.get_profile_dict(db, user_id)
      字典（空值 → "未指定" / []）
        ↓ ① 验证 validate_user_info：禁用词 + 长度截断
        ↓ ② 转换 format_profile_for_injection：数组 join("、")
        ↓ ③ 填充 inject_user_info_to_template：把 {key} 换成值
最终提示词（不再含未替换的占位符）
```

## 核心概念

| 字段 | 类型 | 说明 | 对应占位符 |
| --- | --- | --- | --- |
| user_id | 外键（unique） | 关联 users 表，一对一 | — |
| target_job | String(128) | 目标岗位，可空 | `{target_job}` |
| years_experience | String(64) | 工作年限描述，可空 | `{years_experience}` |
| target_level | String(32) | 初/中/高级，可空 | `{target_level}` |
| target_skills | JSON | 已掌握技能数组，可空 | `{target_skills}` |
| weak_topics | JSON | 薄弱点数组，可空 | `{weak_topics}` |
| learning_goal / learning_style / interview_focus / long_term_summary | — | 学习目标 / 风格 / 面试重点 / 长期摘要 | 同名占位符 |

**三层处理**（`app/agent/prompt_layer.py`）：

1. **验证层** `validate_user_info(user_info_dict)`：`FORBIDDEN_KEYWORDS = ["<script", "javascript:", "onclick", "prompt(", "eval("]`，命中直接 `raise ValueError`；`MAX_LENGTH = {"target_job":128, "years_experience":64, "target_level":32}` 超长截断；`None` → `""`。
2. **转换层** `UserProfileService.format_profile_for_injection(profile_dict)`：数组 → `"Python、FastAPI"`（`"、".join(...)`），空 → `"未指定"`；所有值 `str()`。
3. **填充层** `inject_user_info_to_template(template_content, user_info_dict)`：对每个 key 做 `placeholder = "{" + key + "}"`，存在就用 `str(value)` 字面替换。

**空值兜底** 在 `get_profile_dict`：没画像 / 字段为空 → `"未指定"`（数组为 `[]`）。

## 流程与对比

**四个智能体的占位符需求（不同场景注入的东西不一样）：**

| Agent | 核心职责 | 需要的占位符 |
| --- | --- | --- |
| 流程总控 `flow_controller` | 意图识别与任务分发 | 无（流程编排角色） |
| 资料解析 `resume_parser` | 提取信息写入用户表 | 岗位、经验、技能、薄弱点（输出字段与表结构一致） |
| 出题题库 `quiz_generate_workflow` | 基于画像个性化出题 | 岗位、职级、目标技能、薄弱项 |
| 面试主考官 `interview_host` | 模拟岗位真实面试提问 | 岗位、职级、薄弱点、核心技能 |
| 面试评测 `interview_evaluator` | 回答质量打分与建议 | 目标岗位标准、当前职级要求 |
| 难点学习 `difficulty_learner` | 薄弱知识点定制化讲解 | 岗位需求、职级标准、知识薄弱点 |
| 笔记归档 `note_archiver` | 全流程内容结构化整理 | 无需额外占位符 |

**注入的五个动作：数据取出 → 安全检查 → 格式转换 → 填空拼接 → （日志）**。例：画像「岗位：Python 后端工程师｜职级：中级｜技能 Python、FastAPI、MySQL｜待补强 异步编程、设计模式、缓存策略」→ 转换后「核心：熟练 Python、FastAPI、MySQL；提升：需补强异步编程、设计模式、缓存策略」→ 填进 `{target_job}` 等占位符。

**验证层的拦截例子**：`target_job = "<script>alert(1)</script>"` → 命中 `<script` → `ValueError("用户信息包含禁用内容: <script")`；`target_job` 超过 128 字 → 截到 128 字。

## 常见误区

- **直接把数组 `str()` 进模板**：`['Python', 'FastAPI']` 带引号带括号；要先 `"、".join(...)`。
- **空值注入成字符串 "None"**：`get_profile_dict` 把空值统一成「未指定」，别自己 `str(None)`。
- **不做校验就替换**：用户信息也是外部输入，要过禁用词与长度。
- **占位符写成 `{{target_job}}`**：`inject_user_info_to_template` 只认单花括号的字面量 `{key}`。
- **以为每个占位符都会出现在每个模板里**：只有包含该占位符的模板才会替换它；`flow_controller` 根本不用用户变量。
- **以为改了画像就自动生效**：画像是运行时读的，下一次 `build_personalized_prompt` 才会用新值。

## 自测（带答案）

1. 三层处理分别做什么？
   答：验证（禁用词检查 + 长度截断）、转换（数组变「、」连接文本、空值「未指定」）、填充（`{key}` 字面替换）。
2. `target_skills = ["Python", "FastAPI"]` 最终变成什么？
   答：`"Python、FastAPI"`。
3. 用户没有画像时，占位符会被替换成什么？
   答：`"未指定"`（数组类为空列表 → 转换时也成「未指定」）。
4. 禁用词表里有哪些？
   答：`<script`、`javascript:`、`onclick`、`prompt(`、`eval(`。
5. 哪类智能体不需要占位符？
   答：流程总控（`flow_controller`）做流程编排，不需要用户变量。

## 面试题

1. **提示词里怎么做到「千人千面」？**
   答：模板留 `{变量}` 占位符；运行时从用户画像表读数据，验证、格式化成文本，再逐个替换占位符，拼成这份用户专属的提示词。同一份模板适配所有人。
2. **动态注入有什么风险，怎么防？**
   答：用户输入不可信。防三件事：禁用词（脚本、eval 之类）直接拒绝；长度截断防超长；空值兜底防止模板缺段。替换用字面量替换，不让用户内容被当成模板语法解释。
3. **为什么画像要用 JSON 字段存数组？**
   答：技能、薄弱点是列表，结构化存储便于取用与格式化（join 成文本）；不是把整串逗号文本存一列。
