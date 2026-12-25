# 模型参数调优：把输出精度拧在三个旋钮上

## 一句话说清

模型参数分三类——**基础配置、采样生成、请求稳定**；调参不是为了「调出好文采」，而是为了让同一类任务的表现可预期：该稳的稳（低 temperature），该长的够长（max_tokens），该断的能断（timeout）、该重试的能重试（max_retries）。

## 要解决的问题

1. 同一个提示词，为什么有时严谨、有时胡扯？
2. 回答被拦腰截断、重复车轱辘话、长时间不返回，分别调哪个参数？
3. 哪些参数应该显式写死，不能靠默认值？
4. 做结构化抽取这类任务，参数怎么配才稳？

## 知识地图

```
模型参数
├─ 基础配置：model（模型名）、base_url / api_key（接入）、最大上下文
├─ 采样生成：temperature、top_p、max_tokens、presence_penalty、frequency_penalty、stop、seed
└─ 请求稳定：timeout、max_retries、streaming（流式）、stream_usage
```

## 核心概念

| 参数 | 管什么 | 调高的后果 | 调低的后果 | 本项目的值 |
| --- | --- | --- | --- | --- |
| `model` | 用哪个模型 | — | — | `deepseek-chat`（可在 `.env` 改） |
| `temperature` | 采样随机程度（0 最确定，越大越发散） | 更有创意，更易跑偏 | 更稳定、更重复 | 默认 `0.7` |
| `top_p` | 核采样：只在累积概率前 p 的词里选 | 候选更多样 | 更保守 | 未显式设 |
| `max_tokens` | 单次回复输出上限 | 更长，但更慢更贵 | 被截断 | 默认 `1024` |
| `stop` | 遇到指定字符串就停 | — | — | 按需 |
| `timeout` | 单次请求超时秒数 | 等更久 | 网络抖就失败 | 显式设置 |
| `max_retries` | 失败自动重试次数 | 更大可用性 | 出错更快暴露 | 显式设置 |
| `streaming` | 是否流式返回 | 首字快、可打字机 | 一次性拿到 | `True` |

> 「本项目的值」取自后端 `app/core/settings.py`：`deepseek_temperature` 默认 0.7、`deepseek_max_tokens` 默认 1024，都可被 `.env` 里的 `DEEPSEEK_TEMPERATURE` / `DEEPSEEK_MAX_TOKENS` 覆盖；`app/agent/llm.py` 构造 `ChatOpenAI` 时固定 `streaming=True`。

## 流程与对比

**三套典型配置**

| 任务 | temperature | max_tokens | 说明 |
| --- | --- | --- | --- |
| 结构化抽取 / 分类 / 生成 JSON | 0 ~ 0.3 | 按 schema 定，留余量 | 要稳定、可校验，宁可重生 |
| 面试题生成 / 学习计划 | 0.5 ~ 0.8 | 1024+ | 要一点变化，但不能跑偏 |
| 文案润色 / 头脑风暴 | 0.8 ~ 1.0 | 按需 | 要发散 |

**四种症状对表**

| 症状 | 先查参数 | 再查什么 |
| --- | --- | --- |
| 内容重复、车轱辘话 | 调低 `frequency_penalty`（或调低 temperature） | 提示词是否没说「分点、不要重复」 |
| 回答被截断、JSON 不完整 | `max_tokens` 是否太小 | `finish_reason == "length"`；补全上限或让输出更短 |
| 请求超时 | `timeout`、`max_retries` | 网络 / 服务端；流式 vs 非流式的差别 |
| 输出跑偏、答非所问 | temperature 是否太高 | 提示词变量、上下文是否塞太多 |

**结构化输出为什么要低温 + 校验**：temperature=0 也不能保证 JSON 合法，仍要 `json.loads`，失败重试；带 retry 的失败比抛异常给用户好。

## 常见误区

- **依赖默认值**：不同 SDK、不同模型的默认 temperature / max_tokens 不一致，写死在配置里并让 `.env` 可覆盖更稳。
- **以为 temperature=0 就是确定性**：服务端并行计算等因素仍可能带来细微差异；只是「更稳定」。
- **只调 temperature 不设上限**：`max_tokens` 太小会把 JSON 截断，前端报解析错误。
- **把提示词问题当参数问题**：提示词里没给变量、没给规则，怎么调都没用。

## 自测（带答案）

1. temperature 与 top_p 的区别？
   答：temperature 缩放整个概率分布的平滑度；top_p 只在累积概率前 p 的候选里采样。一般只调一个。
2. 回复总被截断先看什么？
   答：先看 `max_tokens` 是否过小、返回的 `finish_reason` 是否为 length。
3. 为什么要把 temperature 放进配置、允许 .env 覆盖？
   答：不同任务对稳定性的要求不同，同一个代码库要能按环境调；也便于实验对比。
4. `streaming=True` 影响的是什么？
   答：返回方式——边生成边推；首字延迟更低，前端可做打字机，不改变生成内容本身。

## 面试题

1. **怎么让模型稳定产出可解析的 JSON？** 答：低 temperature + 明确 schema + 解析校验 + 失败重试（必要时回退模板）。
2. **生产上模型调用怎么防抖？** 答：超时、重试（指数退避）、熔断降级、幂等；把参数写进配置可调。
3. **调参能替代提示词工程吗？** 答：不能。参数只影响采样，不改模型知识；约束和输入仍靠提示词与工程编排。
