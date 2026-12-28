# -*- coding: utf-8 -*-
"""生成 notes/prompt-engineering 的 11 篇正文（提示词工程化：模板、版本与变量注入）。"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "notes" / "prompt-engineering"
OUT.mkdir(parents=True, exist_ok=True)

NOTES = {}

NOTES["01-why-prompt-management.md"] = """# 为什么提示词要工程化管理：把零散文案变成可复用的资产

## 一句话说清

提示词不该是写在代码里的一串字符串，而是要被存储、版本化、可回滚、可注入、可追溯的业务资产；没有这套管控，改一次坏一次，坏了还找不回。

## 要解决的问题

1. 输出格式错乱、内容偏离，直接让前端渲染异常——问题出在提示词还是模型？
2. 效果随迭代衰减，没有版本记录，怎么还原到「上次那一版」？
3. 有人私自改了系统提示词却没留痕，链路为什么就断了？
4. 硬编码、无快照、大一统提示词，这三种土法分别死在哪？
5. 一套提示词管理体系到底由哪几块组成？

## 知识地图

```
提示词失控的三种表现
  ├─ 输出偏差    → 格式错 / 内容偏 → 前端渲染异常
  ├─ 效果衰减    → 无版本记录 → 回不到旧状态
  └─ 协同失效    → 私自修改无日志 → 业务流程断裂
        ↓ 根源：系统提示词缺规范化管理
三种原始做法
  ├─ 硬编码存储   → 没存档，历史效果难复刻
  ├─ 无版本快照   → 效果退化无法回退
  └─ 大一统提示词 → 指令冲突、信息遗忘、易故障
        ↓
工程化四标准：模板化 · 版本化 · 可追溯 · 规范化
        ↓
双框架分工
  ├─ Hermes   管「存与控」：模板仓库、业务数据持久化
  └─ LangChain 管「用与生成」：模板编排、对接大模型
        ↓
业务流转：模板设计 → 数据存档 → 动态注入 → 日志归档 → 异常回退
```

## 核心概念

| 概念 | 含义 |
| --- | --- |
| 用户提示词 | 用户当下输入的话，量小、随机、不可控 |
| 系统提示词 | 决定智能体「是谁、怎么干、按什么格式答」的指令，**才是核心管控对象** |
| 硬编码存储 | 把提示词写进代码字符串：无存档、改一次要发一次版，历史效果难复刻 |
| 大一统提示词 | 一个巨型 prompt 塞进所有业务：指令冲突、上下文淹没、维护牵一发动全身 |
| 版本快照 | 每次改动存一行新版本，旧版本原样留着，随时能切回去 |
| 模板分类 | 按角色 / 业务场景拆分与归类，一个智能体一份专属模板 |
| 运行日志 | 记录一次调用用了哪个模板、什么参数、结果如何，用于回溯定位 |
| 模板化 · 版本化 · 可追溯 · 规范化 | 工程化体系的四把尺子 |

## 流程与对比

**三种做法，三种结局：**

| 做法 | 上手成本 | 出问题的时候 | 适用 |
| --- | --- | --- | --- |
| 硬编码 | 最低 | 只能改代码、重新发版；旧效果无据可查 | 一次性脚本、原型验证 |
| 大一统提示词 | 低 | 加一句要求扰动了另一段规则，输出忽好忽坏 | 单场景的简单 demo |
| 工程化模板 | 要先建表、建缓存 | 按版本回滚、按模板定位、按占位符适配 | 多智能体、长周期项目 |

**「模板设计 → 数据存档 → 动态注入 → 日志归档 → 异常回退」这条链路的一次完整走法：**

1. 模板设计：写系统提示词，用占位符留出个性化位置；
2. 数据存档：存进数据库表，带上版本号与是否生效；
3. 动态注入：按用户画像把占位符填实；
4. 日志归档：记下这次用了哪个模板、哪些参数；
5. 异常回退：新版本效果变差，把生效位切回旧版本。

## 常见误区

- **「提示词写得好就行，要什么管理」**：从「能跑」到「一直能跑」差的是管理。没有版本号，一次「随手优化」就可能回不去。
- **「再写长一点、写细一点就能涵盖所有场景」**：大一统 prompt 越长，指令冲突和信息遗忘越明显，一个智能体只该有一个业务目标。
- **「给简单任务也上全套体系」**：单提示词只适合简单原型验证；复杂多智能体项目才必须拆分与模块化。
- **「管提示词就是多写几个文件」**：没有版本、状态位、缓存、回滚接口，文件只是文件。

## 自测（带答案）

1. 系统提示词失控的三种典型表现是什么？
   答：输出偏差（格式错、内容偏，前端渲染异常）、效果衰减（无版本记录，回不去）、协同失效（私改无日志，流程断裂）。
2. 为什么大一统提示词会出问题？
   答：多个业务逻辑混在一起互相干扰；指令体量太大模型容易「遗忘」规则；改一处可能牵动整条链路。
3. 两个框架各管什么？
   答：Hermes 管「存与控」（模板仓库、持久化）；LangChain 管「用与生成」（模板编排、调模型）。
4. 工程化的四个标准是什么？
   答：模板化、版本化、可追溯、规范化。

## 面试题

1. **你们项目的提示词怎么管的？**
   答：系统提示词放数据库表、按「智能体 + 场景」分模板、一行一个版本、`is_active` 只能有一条生效；启动时把生效模板预热到 Redis，读取时先缓存后数据库；改坏了用回滚接口把生效位切回旧版本。用户画像通过占位符在运行时注入。
2. **为什么提示词要版本化？**
   答：提示词是「软代码」——改一行文字就改了模型行为。没有版本快照，效果退化时无旧版可回；没法对比、没法追责、也没法回滚。
3. **提示词应该存代码里还是数据库里？**
   答：原型可以硬编码；多智能体项目应存数据库——可热切换、可回滚、可被多个智能体共享公共段，改内容不必发版。
"""

NOTES["02-behavior-guidelines.md"] = """# 高价值提示词的行为准则：先求稳，再求快

## 一句话说清

好提示词不是把话说满，而是把一套稳定的工程行为约束写进去——想清楚再动手、简单优先、只改必须改的、以可验证的成功标准闭环。

## 要解决的问题

1. 需求理解偏差、代码越来越复杂、修一个 bug 又冒出两个——病根在哪？
2. 「快」和「稳」冲突时怎么选？
3. 四条准则分别约束的到底是什么行为？
4. 复杂任务和琐碎任务，规则要不要一样用？
5. 规则写进提示词之后，凭什么算落地了？

## 知识地图

```
行为准则（顶层总纲：稳 > 快）
  ├─ 一、编码前先深度思考：想不清楚，绝不动手
  │      列假设 → 对齐需求 → 优化方案 → 及时停问
  ├─ 二、简单性优先：用最直接的方式解决问题
  │      不加戏（四不） + 二八法则
  ├─ 三、手术式精准修改：只动必须动的地方
  │      单一职责 + 最小化原则
  └─ 四、目标驱动闭环：先定义「怎样算成功」
         理解标准 → 主动自检 → 快速迭代 → 坦诚沟通 → 测试先行 → 结果说话
                ↓
分场景使用：新功能 / 改老代码 / 交付前 / 琐碎任务
                ↓
一句话行动：先求稳，再求快；先做对，再做好
```

## 核心概念

| 准则 | 核心思想 | 落地动作 |
| --- | --- | --- |
| 顶层总纲：稳 > 快 | 先保证可靠性，再谈速度 | 复杂任务走完整流程；低风险琐碎任务可简化 |
| 先思考 | 想不清楚，绝不动手 | 列出前置假设、对齐需求解读、优化方案、及时停问 |
| 简单性优先 | 用最直接的方式解决，拒绝过度设计 | 不添多余功能、不设复杂抽象、不增冗余容错、不做过早优化 |
| 二八法则 | 20% 工作量解决 80% 核心问题 | 先实现关键路径，别为「万一」提前堆代码 |
| 手术式修改 | 只改动必须改的地方 | 单一职责：一次只解决一个问题；优先局部编辑 |
| 目标驱动闭环 | 先定义「怎样算成功」，再实现→验证→迭代 | 理解标准、主动自检、快速迭代、坦诚沟通、测试先行、结果说话 |

## 流程与对比

**四种场景，四条准则的权重不一样：**

| 场景 | 怎么用 |
| --- | --- |
| 从零开发新功能 | 定义边界，快速搭建，拒绝过度设计，低成本验证 |
| 修改老代码 / 修 Bug | 精准修改，只做局部变更，不顺手重构历史代码，降低破坏风险 |
| 代码写完准备交付 | 对照标准自检，跑测试用例，守住最后一关 |
| 极其简单的琐碎任务 | 灵活处理，效率优先，少走流程 |

**「稳」和「快」的账：** 图快 → 返工 + 故障 → 长期更慢；想清楚再写 → 一次做对 → 短期慢、长期快。口诀：**复杂任务要稳，简单任务可快**。

## 常见误区

- **「先猜着写，错了再改」**：猜错要返工，成本远高于花时间问清楚。宁可慢一点开始，也不要错误地开始。
- **「不提前做容错，以后会出事」**：为「万一」的极端场景堆大量未经验证的冗余代码，是过度设计。
- **「顺手把看到的都改优雅」**：一次改一个地方；多处改动叠在一起，出了问题定位不到。
- **「测过正常输入就算验证了」**：只测「好」的输入、不测「坏」的输入，等于没测。
- **「规则写进提示词就会自动遵守」**：行为准则写进提示词只是第一步，后面还要靠检查清单和自检把它坐实。

## 自测（带答案）

1. 顶层总纲是什么？为什么？
   答：稳 > 快。图快会带来返工与故障，长期反而更慢；低风险的琐碎任务可作为例外简化流程。
2. 「二八法则」在这套准则里怎么用？
   答：用 20% 的工作量解决 80% 的核心问题——聚焦关键路径、先实现核心功能，不为边角场景提前堆代码。
3. 「手术式修改」的两个关键词？
   答：单一职责（一次只解决一个问题）和最小化原则（优先局部编辑，只动必须动的）。
4. 「目标驱动闭环」的六个动作？
   答：理解标准、主动自检、快速迭代、坦诚沟通、测试先行、结果说话。
5. 为什么「猜」比「问」更浪费时间？
   答：靠主观猜测填补信息空白极易返工，成本远高于先花时间确认需求。

## 面试题

1. **你怎么让 AI 写出来的代码更稳？**
   答：在提示词里把行为约束写死：先列假设再动手、简单优先不过度设计、只做最小必要修改、先定义成功标准并跑验证。
2. **AI 编码时总爱顺手重构、越改越多，怎么约束？**
   答：加「手术式修改」规则：一次只解决一个问题，优先局部编辑，只动必须动的地方；并在提示里明确不许顺手重构历史代码。
3. **为什么说规则不难，难在落地？**
   答：四条准则都是常识，难的是每次都执行——要靠验收清单、自检与测试把它变成流程，而不是靠一次性的口号。
"""

NOTES["03-scene-splitting.md"] = """# 按场景拆分提示词：一个智能体，一份专属模板

## 一句话说清

拆分的黄金法则是「一个智能体一份专属模板」：先按业务场景把智能体归类，再让每份模板只服务一个智能体的单一业务目标。

## 要解决的问题

1. 一个「大一统」的提示词，到底坏在哪？
2. 该按什么维度拆——页面、用户、还是智能体？
3. 业务场景和智能体是什么关系？
4. 项目里到底有哪几个智能体、各归哪个场景？
5. 拆到什么程度算合适？

## 知识地图

```
拆分的黄金法则：一个智能体（Agent），一份专属模板
        ↓
先归场景（功能相似的智能体归一类）
  ├─ 面试出题：资料解析、出题题库、模拟面试、面试教练
  └─ 学习规划：难点攻克、笔记生成
        ↓
每个模板只服务一个业务目标，设计核心各不相同
        ↓
落到项目：AGENT_CONFIG —— agent_name ↔ scene ↔ 中文名 的映射表
```

## 核心概念

- **黄金法则**：一个智能体，一份专属模板。
- **划分逻辑**：模板设计必须服务于智能体的单一业务目标。
- **场景归类**：把功能相似的智能体归为一类，形成业务场景。
- **设计核心**：同一个场景里，不同智能体考量的侧重点不同（面试出题看岗位匹配度、题目难度、考察知识点；学习规划看薄弱点、学习进度、个性化提升方案）。

## 流程与对比

**两个核心业务场景：**

| 业务场景 | 涉及智能体 | 设计核心 | 一句话举例 |
| --- | --- | --- | --- |
| 面试出题 | 资料解析、出题题库、模拟面试、面试教练 | 岗位匹配度、题目难度、考察知识点 | 「请为『Java 后端工程师』岗位生成 3 道中等难度的并发编程面试题。」 |
| 学习规划 | 难点攻克、笔记生成 | 用户薄弱点、学习进度、个性化提升方案 | 「针对用户在『动态规划』这一算法知识点的薄弱情况，结合当前复习节奏，制定一份为期一周的学习计划。」 |

**项目里真实的智能体映射（`AGENT_CONFIG`，8 条）：**

| agent_name | scene | 中文名 |
| --- | --- | --- |
| flow_controller | workflow | 流程总控 Agent |
| resume_parser | resume | 资料 & 简历解析 Agent |
| quiz_generate_workflow | quiz | 出题题库 Agent |
| learning_evaluator | quiz_evaluation | 学习测评评分 Agent |
| interview_host | interview | 面试主考官 Agent |
| interview_evaluator | evaluation | 面试评测 Agent |
| difficulty_learner | study | 难点学习 Agent |
| note_archiver | note | 笔记归档 Agent |

> 注意：早期方案里列的是 7 个智能体；真实代码的 `AGENT_CONFIG` 是 8 条，多出来的 `learning_evaluator`（`quiz_evaluation`）负责学习测评评分。

**大一统 vs 一 Agent 一模板：**

| | 大一统提示词 | 一 Agent 一模板 |
| --- | --- | --- |
| 指令关系 | 多业务逻辑混在一起，互相干扰 | 一份模板只管一件事 |
| 输出稳定 | 指令太长，模型易遗忘规则 | 规则短、边界清 |
| 维护 | 改一处可能全链路异常 | 改哪个智能体只动哪份模板 |
| 版本 | 整包一个版本，无法单独回滚 | 每个智能体独立版本、独立回滚 |

## 常见误区

- **按页面拆 / 按用户拆**：应该按智能体职责拆。同一个页面下可能同时有「出题」和「评分」两个智能体。
- **一个模板管好几个业务**：只要模板里出现两个业务目标，就回到了大一统的老路。
- **把公共规则也塞进每个私有模板**：通用规则应抽到公共模板（全局一份），私有模板只写「这个 Agent 独有的事」。
- **以为拆得越碎越好**：拆到「一个智能体一份」即止；再按句子拆，只会多出无意义的维护量。

## 自测（带答案）

1. 提示词拆分的黄金法则是什么？
   答：一个智能体（Agent），一份专属模板。
2. 拆分的划分逻辑是什么？
   答：模板设计必须服务于智能体的单一业务目标；功能相似的智能体归为一类，形成业务场景。
3. 「面试出题」这个场景的设计核心是哪三点？
   答：岗位匹配度、题目难度、考察知识点。
4. 项目里 `AGENT_CONFIG` 有多少个智能体？多出的那个负责什么？
   答：8 个（早期方案里列了 7 个）；多出来的是 `learning_evaluator`（scene=quiz_evaluation），负责学习测评评分。

## 面试题

1. **一个多智能体项目里，提示词怎么划分？**
   答：按业务场景归类、按智能体拆分——一个 Agent 一份专属模板，模板只服务一个业务目标；公共规则抽出来复用。这样版本独立、改一处不影响别的智能体。
2. **为什么不能用一个超长提示词搞定所有 Agent？**
   答：指令互相干扰、模型「遗忘」规则、改一处牵动全链路；没法单独版本化，也没法单独回滚。
3. **拆分和公共模板矛盾吗？**
   答：不矛盾。拆分解决的是「私人任务独立」，公共模板解决的是「共同规则复用」——公共底座 + 私有模板双层架构。
"""

NOTES["04-three-part-template.md"] = """# 三段式模板：开篇定规矩、中部填内容、结尾兜底

## 一句话说清

一份可维护的提示词模板固定三段：开篇写死角色与输出约束（定规矩），中部留变量占位（填内容），结尾写异常兜底（防意外）；通用段再抽出来做公共片段。

## 要解决的问题

1. 一份提示词模板应该长成什么结构？
2. 角色、输出格式这些「死规矩」写在哪？
3. 「千人千面」怎么在不改模板的前提下实现？
4. 用户信息缺了、数据不对，模型会不会直接罢工？
5. 很多模板都有的排版规则，要每份都抄一遍吗？

## 知识地图

```
提示词模板的固定骨架
  ├─ 开篇 · 固定输出约束（定规矩）
  │     角色定位 / 输出格式 / 基础要求
  ├─ 中部 · 动态变量占位（填内容）
  │     {{变量}} —— 交给运行时替换
  └─ 结尾 · 异常兜底规则（防意外）
        信息缺失 / 数据异常 时怎么办
        ↓
优化：把多处复用的「通用片段」抽进公共片段库
        ↓
一整份：公共片段（通用规则） + 私有模板（三段式） = 完整指令
```

## 核心概念

| 段 | 作用 | 核心价值 | 例子 |
| --- | --- | --- | --- |
| 开篇约束 | 明确角色定位、输出格式和基础要求 | 从源头统一输出风格，避免模型自由发挥 | 「你是一位资深的技术面试官，正在面试高级前端工程师。输出的面试题和答案必须严格按 Markdown 排版。」 |
| 中部变量 | 预留个性化信息接口，运行时替换 | 一份模板适配海量场景，提升复用性 | 「请为 {{求职岗位}} 岗位，围绕 {{核心技术栈}} 生成一套包含基础题、进阶题的面试题。」 |
| 结尾兜底 | 应对信息缺失、数据异常等意外 | 保证流程不中断，避免模型「罢工」 | 「如果用户未提供具体岗位，默认生成『通用软件工程师』岗位的面试题。」 |

**公共片段（公共片段库）**：所有输出都要遵守的通用规则（例如「所有输出必须严格使用 Markdown 格式排版」），抽出来统一维护，不重复写。

## 流程与对比

**把三段拼成一份真实可用的模板（面试主考官为例）：**

```text
# 角色与格式（开篇）
你是面试的主持人，负责提问和交互。每次只提一道问题，等用户回答；用自然语言直接回答，不要包装成 JSON。

# 用户信息（中部）
目标岗位：{target_job}
用户等级：{target_level}
技能背景：{target_skills}
薄弱点：{weak_topics}

# 职责
1. 根据 {target_job} 提出核心面试问题
2. 根据 {target_level} 调整难度
3. 重点考察 {weak_topics} 相关能力

# 兜底
用户信息标注为「未指定」时，按通用软件工程师的中级标准提问，并在开头说明假设。
```

**单花括号还是双花括号？** 常见示例写作 `{{求职岗位}}`（占位符示意）。真实代码用的是**单花括号** `{target_job}`：`inject_user_info_to_template` 里 `placeholder = "{" + key + "}"`，然后 `str.replace`。进入 `ChatPromptTemplate` 之前，系统提示词里的花括号还会被再转义一遍（`{{` / `}}`）以免被当成模板变量。写的时候按后端约定来，别两种混用。

**拆 vs 复用：**

| 场景 | 放哪 |
| --- | --- |
| 「只属于这个智能体」的角色、职责、输出结构 | 私有模板（三段式） |
| 「所有智能体都要遵守」的诚实、安全、排版 | 公共模板 / 公共片段 |

## 常见误区

- **开篇只写角色，不写输出格式**：不写清格式，模型就自由发挥；开篇的「格式约束」要和角色写在一起。
- **忘了结尾兜底**：用户没填岗位、画像为空时，模型要么反问不停，要么编一个——兜底要提前写死默认行为。
- **占位符用了中文或写了双花括号**：代码按 `{target_job}` 这种键名做字面量替换，写错名字就永远替换不上。
- **把模板写得越长越好**：三段够用就别加第四段；规则越多越容易互相干扰。
- **每份模板都抄一遍排版要求**：应抽成公共片段（公共模板）。

## 自测（带答案）

1. 三段式模板的三段分别是什么？
   答：开篇固定输出约束（定规矩）、中部动态变量占位（填内容）、结尾异常兜底规则（防意外）。
2. 开篇约束的「核心价值」是什么？
   答：从源头统一输出风格，避免模型自由发挥。
3. 为什么要留「兜底」？
   答：应对用户信息缺失、数据异常等意外，保证业务流程不中断、避免模型「罢工」。
4. 公共片段的作用？
   答：把通用规则抽出来统一维护，减少重复编写、确保基础规范一致、降低维护成本。
5. 真实代码里占位符是单花括号还是双花括号？
   答：单花括号，如 `{target_job}`；注入时 `"{" + key + "}"` 字面替换。

## 面试题

1. **请你设计一份可复用的提示词模板。**
   答：三段式——开篇写清角色定位与输出格式约束；中部放 `{变量}` 占位符留待运行时注入；结尾写异常兜底（信息缺失/数据异常时怎么答）。通用规则抽公共片段。
2. **为什么提示词模板要「固定骨架」？**
   答：骨架保证了规范性与一致性：约束在最前不会被淹没，变量位置固定便于注入，兜底在最后处理意外。换人维护也能照着写。
3. **模板变量注入会不会有安全问题？**
   答：会。用户信息是外部输入，必须做校验——禁用词检查、长度截断、空值兜底后再替换，避免被注入恶意内容。
"""

NOTES["05-version-table.md"] = """# 提示词版本控制：prompt_templates 表怎么设计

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
"""

NOTES["06-public-template-and-redis.md"] = """# 公共模板与 Redis 缓存：一次定义，多处复用

## 一句话说清

把「所有智能体都要遵守」的通用规则（诚实、安全、语气）抽成 `template_type=2`、`agent_name` 为空的公共模板；启动时把所有生效模板以 hash 预热进 Redis，读取时先查缓存、未命中再回源数据库。私有模板与公共模板拼成最终提示词——但这份代码里公共模板的 scene 与读取用的 key 对不上，用之前要留意。

## 要解决的问题

1. 通用规则（不许编造、注意安全）每个模板都要抄一遍吗？
2. 每次调模型都去查一次数据库，慢不慢？
3. 公共规则更新了，所有智能体怎么同步生效？
4. 公共模板和私有模板怎么拼、谁在前？
5. Redis 挂了，整个提示词系统是不是就完了？

## 知识地图

```
公共模板 template_type=2 · agent_name IS NULL · scene='common'
        ↓
启动 lifespan：load_all_effective_to_redis(db)
        ↓  所有 is_active=1 的行 → HSET prompt:templates:active
       field = {agent_name}:{scene}   /   无 agent_name → __common__:{scene}
        ↓
读取：get_template_by_agent_scene(agent, scene, db)
        ① Redis HGET（decode_responses 的 JSON 串 → dict）
        ② 未命中 / 无 Redis → 回源数据库（is_active=1）
        ↓
拼接：get_full_prompt → 公共内容 + "\\n---\\n" + 私有内容
```

## 核心概念

- **公共模板**：`agent_name` 为 NULL、`template_type=2`，集中存放所有智能体共用的基础规则。
- **私有模板**：`agent_name` 有值、`template_type=1`，写这个智能体独有的角色与任务。
- **缓存**：Redis hash，key 是 `prompt:templates:active`；field 是「agent:scene」，value 是 JSON。
- **缓存预热**：应用启动时（FastAPI `lifespan`）把全部生效模板写进 hash。
- **降级**：Redis 连接失败 → `use_redis=False`，之后直接查数据库。

## 流程与对比

**1) 预热（`prompt_template_service.py` 68–98 行）**

```python
templates = db.query(PromptTemplate).filter(PromptTemplate.is_active == 1).all()
pipe = self.redis_client.pipeline()
pipe.delete(self.templates_key)               # "prompt:templates:active"
for template in templates:
    field = f"{template.agent_name}:{template.scene}" if template.agent_name else f"__common__:{template.scene}"
    pipe.hset(self.templates_key, field, json.dumps({...}, ensure_ascii=False))
pipe.execute()
```

**2) 读取私有模板（100–137 行）**：先 `HGET prompt:templates:active {agent}:{scene}`，没有再从库里按 `agent_name==… and scene==… and is_active==1` 回源。

**3) 拼接（139–176 行）**：

```python
if common_content:
    return common_content + "\\n---\\n" + private_content
return private_content
```

公共在前、私有在后——先立通用规矩，再交代这件事怎么做。

**4) 启动处（`main.py` lifespan）**：`db = next(get_db())` → `prompt_template_manager.load_all_effective_to_redis(db)` → `finally: db.close()`。Redis 不可用时 `use_redis=False`，启动日志打印「Redis 不可用，将使用数据库查询」。

**读代码发现的一个坑：公共模板取不到**

- 预热写入时，公共模板（`agent_name` 为空）的 field 是 `__common__:{template.scene}`。种子数据里公共模板的 `scene` 是 `common`（id 65/66/81）→ 实际 key 是 `__common__:common`。
- 读取时，`get_full_prompt(agent_name, scene)` 里查的是 `__common__:{scene}`（scene 是智能体自己的场景，如 `quiz`）→ `__common__:quiz` 不存在；数据库回源用的是 `agent_name IS NULL AND scene == scene` → 也查不到（公共行 scene 为 `common`）。
- 结果：按这份种子 + 这份代码，「公共 + 私有」的拼接走不到公共段。修法二选一：种子把公共模板的 scene 设为各智能体同场景，或 `get_full_prompt` 固定按 `common` 去找公共模板。（静态读代码结论；改动前先在环境里实测确认。）

## 常见误区

- **改了模板没刷新缓存**：Redis 里还是旧值。所有写路径（新版本、回滚）之后都要调用 `load_all_effective_to_redis`。
- **公共模板里写具体任务**：公共只放通用规则（诚实、安全、格式），任务相关的放私有模板。
- **拼接顺序反了**：先公共后私有；反了会让私有规则被通用规则覆盖。
- **以为公共模板完全按 template_type 过滤**：代码的公共回源只按 `agent_name IS NULL` 与 `scene`，不看 template_type。
- **Redis 挂了就没法用**：代码有降级——`use_redis=False`，直接查库。
- **给公共模板起 `agent_name='common'`**：约定是「公共模板 agent_name 为空、scene 可为 common」；项目代码按 `agent_name IS NULL` 判公共。

## 自测（带答案）

1. 公共模板和私有模板在表里怎么区分？
   答：公共：`agent_name` 为 NULL、`template_type=2`；私有：`agent_name` 有值、`template_type=1`。
2. 预热写的 Redis key、field、value 分别是什么？
   答：key 是 `prompt:templates:active`（hash）；私有 field 是 `{agent_name}:{scene}`，公共 field 是 `__common__:{scene}`；value 是模板 JSON 串。
3. 拼接顺序是什么？
   答：公共内容在前、私有内容在后，中间以 `\\n---\\n` 分隔。
4. 读代码看到的公共模板坑是什么？
   答：种子公共模板的 scene 是 `common`，而读取查的是 `__common__:{智能体场景}`；DB 回源也按 scene 相等过滤，取不到公共段。
5. Redis 不可用会怎样？
   答：启动时 ping 失败 → `use_redis=False`；之后读取直接查数据库，系统仍可工作。

## 面试题

1. **为什么把提示词模板放 Redis 缓存？**
   答：模板是高频读、低频写的数据；放内存 hash 后每次组装提示词是毫秒级读取，不用每次打数据库。启动预热让第一条请求也不用等回源。
2. **缓存和数据库不一致怎么办？**
   答：所有写路径（新版本、回滚）之后调用统一的预热方法重建 hash（先 delete 再批量 hset），保证缓存是「当前所有生效模板」的快照；读时缓存未命中再回源数据库兜底。
3. **公共模板修改后，怎么让所有智能体都生效？**
   答：公共模板只存一份；改完后重新预热缓存，`get_full_prompt` 每次拼接时都会重新取公共段——所有智能体自动同步。
"""

NOTES["07-rollback.md"] = """# 版本回滚：一条 template_id 把生效切回去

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
"""

NOTES["08-variable-injection.md"] = """# 变量注入：同一份模板怎么变成「你的」提示词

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
"""

NOTES["09-personalized-prompt-delivery.md"] = """# 个性化提示词怎么接到聊天链路：从画像到 system prompt

## 一句话说清

流式聊天里，只有调用方带了 `agent_name` 和 `scene`，才会去走 `build_personalized_prompt`；没有就走默认兜底提示词。拼好的提示词还要经过花括号转义、叠加记忆里的系统提示和 RAG 规则，才进入 `ChatPromptTemplate`。

## 要解决的问题

1. `build_personalized_prompt` 到底被谁调用、什么时候调？
2. 普通聊天没有 agent，也用模板吗？
3. 提示词里本身有 `{` `}`（比如 JSON 示例），LangChain 模板会不会炸？
4. 记忆和 RAG 检索出来的东西，怎么和个性化提示词合在一起？
5. 这条链路的完整顺序是什么？

## 知识地图

```
POST /sessions/{id}/stream-chat   （stream_chat_service）
  ├─ 预写占位 ChatMessage，拿 row.id
  ├─ if agent_name and scene:
  │      system_prompt = build_personalized_prompt(db, user_id, agent_name, scene)
  │         get_profile_dict → validate_user_info → format_profile_for_injection
  │         → get_full_prompt（公共+私有）→ inject_user_info_to_template
  │         → log_personalized_prompt_generated
  │   else: system_prompt = None（走默认兜底）
  ├─ 可选 RAG：build_rag_system_prompt(system_prompt, retrieved_text) 追加资料使用规则
  └─ build_stream_chain_context(...)
         MemoryService.load_context → 历史消息
         memory 里的 SystemMessage → 合并进 system_prompt
         system_prompt 的 { } → 转义成 {{ }}
         ChatPromptTemplate(system + history 占位 + {user_input}) | llm
```

## 核心概念

| 概念 | 说明 |
| --- | --- |
| `agent_name` / `scene` | 走个性化模板的开关：两个都有才查模板 |
| `system_prompt = None` | 没有 agent 时的默认路径，由 `build_stream_chain_context` 用兜底提示词 |
| `build_personalized_prompt` | 组合入口：画像 → 校验 → 格式化 → 取模板 → 注入 |
| `log_personalized_prompt_generated` | 把最终提示词打到控制台（`prompt_logger.py`，目前只 print） |
| 花括号转义 | `system_prompt.replace("{", "{{").replace("}", "}}")`，防止被 `ChatPromptTemplate` 误当变量 |
| `memory_system_prompts` | 记忆里带回来的 `SystemMessage` 文本，合并进 system_prompt 后从历史列表移除 |

## 流程与对比

**真实调用顺序（`stream_chat_service.py` 55–110 行）：**

1. 预写一条占位 `ChatMessage`（`status=0`），拿到 `row.id` 供记忆截断用；
2. `if agent_name and scene:` → `build_personalized_prompt(...)`；否则 `system_prompt = None`；
3. 若命中知识问询意图 → 检索片段 → `build_rag_system_prompt(system_prompt, retrieved_text)` 追加「参考资料使用规则」；
4. `log_chain_ready(user_id, session_id, agent_name, scene, provider, len(system_prompt))`；
5. `build_stream_chain_context(db, user_id, session_id, current_message_id=row.id, provider, request_text, system_prompt, rag_context, session_model)`。

**`build_stream_chain_context` 里对 system_prompt 做的事（`prompt_layer.py` 35–133 行）：**

```python
memory_context = MemoryService(db).load_context(...)
history_messages = memory_context["history_messages"]
memory_system_prompts = [str(m.content).strip() for m in history_messages if isinstance(m, SystemMessage) and ...]
if memory_system_prompts:
    system_prompt = "\\n\\n".join([system_prompt, *memory_system_prompts])
safe_system_prompt = system_prompt.replace("{", "{{").replace("}", "}}")
prompt = ChatPromptTemplate.from_messages([
    ("system", safe_system_prompt),
    MessagesPlaceholder(variable_name="history"),
    ("human", "{user_input}"),
])
```

**两条路径的区别：**

| | 带 agent_name + scene | 不带 |
| --- | --- | --- |
| 是否查模板 | 是（个性化提示词） | 否 |
| system_prompt | 公共 + 私有 + 注入后的文本 | `None` → 默认「你是简洁可靠的助手…」 |
| RAG 规则 | 命中意图时追加 | 同样可以追加 |

## 常见误区

- **以为每条聊天消息都会查模板**：只有 stream_chat 收到 `agent_name` 与 `scene` 时才走 `build_personalized_prompt`。
- **不转义就拼进 ChatPromptTemplate**：提示词里的 JSON 示例 `{"score": 0}` 会被当成模板变量 `score`，抛 KeyError 或错位。
- **以为记忆只能给历史消息**：`load_context` 的 `history_messages` 里夹带的 `SystemMessage` 会被挑出来合并进 system_prompt，再从历史里剔除。
- **把日志当持久化**：`prompt_logger.py` 只是 `print`，不落库、没 session_id——想追踪还需要真正写日志表。
- **调换顺序**：个性化提示词先经过校验/格式化再注入；RAG 规则在注入之后才追加。

## 自测（带答案）

1. 什么条件下才会走 build_personalized_prompt？
   答：`stream_chat_service` 收到 `agent_name` 与 `scene` 两个参数都非空时。
2. 没有 agent 时 system_prompt 是什么？
   答：None，由 `build_stream_chain_context` 用默认兜底提示词（「你是一个简洁、可靠的单Agent助手…」）。
3. 为什么要把 system_prompt 的花括号转义？
   答：ChatPromptTemplate 会把 `{…}` 当作模板变量去取值，提示词里的 JSON 示例会被误解析甚至报错。转义成 `{{`/`}}` 后按字面量输出。
4. 历史里的 SystemMessage 去哪了？
   答：被挑出来合并到 system_prompt（用空行连接）之后，从 history_messages 里被剔除。
5. 「个性化提示词已生成」的日志写到哪了？
   答：`prompt_logger.log_personalized_prompt_generated` 只是 print 到控制台，并未写库。

## 面试题

1. **用户画像做的个性化提示词，在聊天链路哪一步接进去？**
   答：在构建 system_prompt 这一步：`stream_chat_service` 里拿到 agent_name/scene 后调 `build_personalized_prompt` 得到提示词，再传进 `build_stream_chain_context` 当 system 消息；之后照常叠加记忆系统提示与 RAG 规则。
2. **「提示词模板里含 JSON」为什么会报错？怎么解决？**
   答：`ChatPromptTemplate` 把 `{` `}` 当变量占位。解决办法是在把它塞进模板前把花括号转义为 `{{` `}}`，或者用 `MessagesPlaceholder` 传已构造好的消息。
3. **普通闲聊和「面试主考官」两种请求，链路有什么不同？**
   答：闲聊不带 agent_name/scene → system_prompt=None 用默认提示词；面试主考官带 agent+scene → 查模板、注入画像、个性化提示词再进链路。
"""

NOTES["10-acceptance.md"] = """# 提示词工程验收：改版、切换、回滚怎么验才算通过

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
| 6 | 模板拼接 | `get_full_prompt(agent, scene, db)` | 公共 + `\\n---\\n` + 私有（注意第 06 篇说的 scene 坑） |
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
"""

NOTES["11-summary.md"] = """# 总结：提示词工程化的四层架构

## 一句话说清

以模块化模板为基础，叠加版本管控、缓存加速、安全注入、工程验收四件能力——把提示词从「手工作坊」升级成可维护的企业级「工业化产品」。

## 要解决的问题

1. 这一整块到底在解决什么、分几层？
2. 四个模块各解决哪一类问题？
3. 核心认知：提示词这个事的关键判断是什么？
4. 整套体系里最容易踩的坑有哪些？
5. 一句话怎么讲清这套体系？

## 知识地图

```
提示词工程化 · 四层工程架构
  ├─ ① 标准化拆分    公共底座 + 私有模板；一智能体一模板；三段式
  ├─ ② 版本与缓存治理 任务版本只增不覆 + is_active + Redis 缓存
  ├─ ③ 个性化动态注入 画像库 → 占位符 → 安全注入渲染
  └─ ④ 全流程工程验收 可回溯、可恢复的验收闭环
        ↓
四大问题 → 四大解法
  秩序混乱 → 公私模板分离
  管理失控 → 版本全量留存
  适配僵化 → 画像动态注入
  交付不可控 → 全链路验收闭环
        ↓
四个「可」：可配置 · 可追溯 · 可个性化 · 可回滚
```

## 核心概念

| 模块 | 解决的核心问题 | 落地铁律 | 核心避坑点 |
| --- | --- | --- | --- |
| 模板标准化拆分 | 角色混淆、指令超载、运维失控 | 单一智能体绑定唯一私有模板 | 拆分不彻底、公私边界错乱 |
| 版本管理与缓存加速 | 版本可追溯（一键回滚）、系统高可用 | 版本只增不覆、状态位管控、冷热分离 | 数据不一致 |
| 用户个性化动态注入 | 打破同质化、分层适配 | 画像库 → 占位符 → 安全注入渲染 | 注入风险、符号冗余、空值无兜底 |
| 全流程工程验收闭环 | 破除黑盒、可回溯可恢复 | 动态组装、可观测控制台 | 重开发轻验收、无可逆运维 |

## 流程与对比

**体系速查（项目里的真实名字）：**

| 东西 | 是什么 |
| --- | --- |
| `prompt_templates` | 模板版本表：agent_name · scene · template_type · template_content · variables · version · is_active · description |
| `user_profiles` | 用户画像表：target_job · target_level · target_skills · weak_topics … |
| `PromptTemplateManager` | 版本管理、缓存预热、读取、拼接、回滚 |
| `AGENT_CONFIG` | 8 条智能体映射（agent_name ↔ scene ↔ 中文名） |
| `prompt:templates:active` | Redis hash：生效模板快照 |
| `get_full_prompt(agent, scene, db)` | 公共 + `\\n---\\n` + 私有 |
| `build_personalized_prompt` | 验证 → 转换 → 注入 |
| `POST /prompt/rollback` | 回滚（body: template_id） |
| `GET /prompt/templates/{agent}/{scene}` | 版本列表（version 降序） |
| `GET /prompt/config/agents` | 智能体配置 |

**一句话链路：** 写模板（三段式）→ 存表（一行一版、is_active 唯一）→ 预热 Redis → 读模板（缓存优先、库兜底）→ 拼公共+私有 → 注入画像 → 进 ChatPromptTemplate → 调模型 → 回滚/切版也靠 is_active + 重建缓存。

## 常见误区

- **只做拆分，不做版本**：模板分了，但改坏了回不去。
- **只存版本，不做缓存**：每次组装提示词都查库，高频请求扛不住。
- **只做注入，不做校验**：用户画像未经检查直接进提示词，可被注入。
- **做完功能不验收**：回滚没测过、Redis 挂了没测过，等于没做。
- **把「7 个智能体」当死数**：项目真实的 `AGENT_CONFIG` 是 8 条（多了 `learning_evaluator`）。
- **以为公共模板自动生效**：代码里公共模板按 `__common__:{scene}` 取，种子 scene 是 `common`——要用之前先核对。

## 自测（带答案）

1. 四层工程架构是哪四层？
   答：标准化拆分、版本与缓存治理、个性化动态注入、全流程工程验收闭环。
2. 四大问题与四大解法？
   答：秩序混乱→公私模板分离；管理失控→版本全量留存；适配僵化→画像动态注入；交付不可控→全链路验收闭环。
3. 四个「可」是什么？
   答：可配置、可追溯、可个性化、可回滚。
4. 模板标准化拆分的落地铁律？
   答：单一智能体绑定唯一私有模板。
5. 一句话总结这套体系？
   答：以模块化模板为基础，叠加版本管控、缓存加速、安全注入、工程验收四件能力。

## 面试题

1. **讲讲你对提示词工程化的理解。**
   答：把提示词当成「软代码」来管：拆成公共底座+私有模板；每个智能体一份、版本只增不覆、is_active 唯一生效；启动预热进 Redis；画像用占位符安全注入；要有版本列表、回滚和验收闭环。核心是四点：可配置、可追溯、可个性化、可回滚。
2. **这套体系里，如果你只能保守一个能力，选哪个？**
   答：版本与回滚。提示词经常改，效果好坏不确定；有版本快照和回滚，就能把「改坏」的代价降到最低。其余能力是加成。
3. **提示词工程化下一步往哪走？**
   答：把「调优→版本→评估」闭起来：每次改动跑一套回归样本（评测集）比分数；用数据决定 is_active 切不切；日志落库、按 session 可回放；公共模板和权限、审计打通。
"""

README = """# 提示词工程化：模板、版本与变量注入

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
"""


def main() -> None:
    for name, body in NOTES.items():
        path = OUT / name
        path.write_text(body, encoding="utf-8")
        print(name, len(body.splitlines()), "lines", len(body), "chars")
    rp = OUT / "README.md"
    rp.write_text(README, encoding="utf-8")
    print("README.md", len(README.splitlines()), "lines")


if __name__ == "__main__":
    main()
