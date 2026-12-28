# 前端落地与验收：从 sources 到「参考了 N 个知识片段」

## 一句话说清

后端把 `sources` 放进 SSE 的 `done` 事件与历史消息里，前端只是把它落到 `UiMessage.sources`，由 `MessageBubble` 统一渲染成可折叠的「参考了 N 个知识片段」；验收就围绕「正常检索、历史回显、闲聊无来源、无关内容不展示」四类场景。

## 要解决的问题

1. 前端改了哪几处？各自负责什么？
2. 流式回答时，来源要等到什么时候才出现？
3. 刷新或切换会话后，来源为什么还在？
4. 怎么测才算「验收通过」？

## 知识地图

```
types/chat.ts        KnowledgeSource { file_name, score, chunk_index?, resource_id?, text?, text_preview? }
                     SessionRecord.sources?     UiMessage.sources?
useSessionStreamSender.ts   done → pending.finish(event.response_text, event.sources)
StudyRoom.vue / InterviewRoom.vue
                     finish(...) → assistantMessage.sources = 非空则赋值，否则 undefined
                     历史映射 → sources: item.sources || undefined
MessageBubble.vue    displaySources = props.message.sources ?? []
                     summary「参考了 N 个知识片段」
                     每条：📄 file_name、相关度 formatScore(score)、text（>160 字折叠）
```

## 核心概念

| 名称 | 说明 |
| --- | --- |
| `KnowledgeSource` | 前端来源类型：`file_name`、`score`、`chunk_index?`、`resource_id?`、`text?`、`text_preview?` |
| `displaySources` | `computed(() => props.message.sources ?? [])`，空数组不渲染 |
| `formatScore` | `` `${Math.round(score * 100)}%` ``，后端给的是 0–1 的小数 |
| `isLongText` | `length > 160` 才需要「展开全文」 |
| `sourceViewKey(idx)` | `${props.message.id}-source-${idx}`，每条消息各自记展开状态 |
| `requestEpoch` / `streamEpoch` | 只认本轮请求的事件，旧流回调直接丢弃，防串写 |
| `syncAfterDone` | StudyRoom 流结束后 `loadMessages(true)` 回拉一次服务端消息 |

## 流程与对比

**流式时**：`delta` 只往 `assistantMessage.text` 追加文本；直到 `done` 才执行 `pending.finish(event.response_text, event.sources)` → `assistantMessage.sources = Array.isArray(sources) && sources.length ? sources : undefined`。所以来源面板在回答结束后才出现。

**历史回显**：`loadMessages` 把 `item.sources` 映射为 `assistantMessage.sources`（`: item.sources || undefined`）。这个 `item.sources` 是后端接口按 chunk_id 回查 chunk 原文后再返回的。

**渲染**：`<details class="source-collapse">`，summary 是「参考了 {{ displaySources.length }} 个知识片段」；每条 `<div class="source-item">` 显示 `📄 {{ source.file_name }}`、`相关度 {{ formatScore(source.score) }}`、原文（长文默认截断，点「展开全文」）。只有 `role === 'assistant' && displaySources.length` 才显示。

**验收用例（四类必测）**

| # | 场景 | 操作 | 期望 |
| --- | --- | --- | --- |
| 1 | 正常检索 | 上传资料等入库成功，问相关的问题 | 回答后出现「参考了 N 个知识片段」，展开有文件名、相关度百分比、原文 |
| 2 | 历史回显 | 发完切去别的会话再切回来 / 刷新页面 | 来源还在，条数与内容一致 |
| 3 | 闲聊无来源 | 发「你好」「谢谢」 | 不显示来源折叠（被 should_retrieve 跳过） |
| 4 | 无关内容不展示 | 问知识库没有的问题 | 低于阈值 → 无来源，模型按兜底提示作答 |

**手工测试步骤**

1. 登录后进入学习/面试房间，上传 PDF / Word / TXT 并选文档类别；
2. 等入库完成（上传接口同步返回 201）；
3. 提问，在浏览器 Network 里看流式响应：`start` → 多个 `delta` → `done`；
4. 检查 `done.sources` 里每条的 `chunk_id / resource_id / chunk_index / file_name / score / text`；
5. 刷新页面/切换会话，确认历史消息仍带来源；
6. 发闲聊，确认无 sources；
7. 发无关问题，确认无 sources；
8. （可选）删除资源后回看历史：来源会显示「该参考片段已被删除」。

**前端的几个小细节**

- 空数组要设成 `undefined`（`sources.length ? sources : undefined`），别让 `displaySources` 显示「参考了 0 个知识片段」。
- 展开状态按 `message.id + index` 存，不按全局下标，否则切消息会串。
- 超过 160 字折叠的是来源原文，不影响正文。
- 流式回调里一定先判断 `requestEpoch === streamEpoch.value && getActiveSessionId() === sessionId`。

## 常见误区

- **只在 done 时取文本，忘了取 sources**：回答有了，来源栏永远不出现。
- **把 score 当 0–100 直接显示**：实际是 0–1，要乘 100 再取整。
- **刷新后来源消失**：没有把历史消息里的 `sources` 映射到 `assistantMessage.sources`。
- **闲聊也带来源**：`should_retrieve` 跳过时不会返回 sources。
- **前端自己按文本搜索 / 自己造来源**：来源只能是后端给的 `sources`。
- **把「参考了 N 个」当成来源是否相关的判断**：它只表示本轮传回了 N 条，相关度要看每条百分比。

## 自测（带答案）

1. `KnowledgeSource` 有哪些字段？
   答：`file_name`、`score`，可选的 `chunk_index`、`resource_id`、`text`、`text_preview`。
2. `score = 0.6234` 显示成什么？
   答：`Math.round(0.6234 * 100) = 62` → `62%`。
3. 为什么「参考了 N 个知识片段」在流式最后才出现？
   答：sources 只在 `done` 事件里，`delta` 阶段只追加文本。
4. 切换会话再回来，来源为什么还在？
   答：后端历史接口返回每条消息的 `sources`（由 `_build_reference_sources` 回查 `knowledge_chunks` 得到），前端映射进 `assistantMessage.sources`。
5. 被引用的 chunk 后来删了，历史里显示什么？
   答：后端回查出空文本并给出「该参考片段已被删除」的提示，前端照常显示该条来源。

## 面试题

1. **前端怎么展示 RAG 的来源？为什么放折叠里？**
   答：`MessageBubble` 用 `displaySources` 渲染 `<details>` 折叠，summary「参考了 N 个知识片段」，展开是每条的文件名、相关度百分比和原文。折叠是为了不打断阅读，同时想看的人能追到原文。
2. **怎么保证流式回答的来源不串到别的会话？**
   答：`useSessionStreamSender` 用自增的 `streamEpoch`，发送时记下 `requestEpoch` 并校验 `getActiveSessionId() === sessionId`，不匹配的回调直接 return；`stopActiveStream` 也是自增 epoch 让旧回调失效。
3. **给这个 RAG 功能设计验收用例，你测哪几类？**
   答：正常检索（有回答有来源）、历史回显（刷新/切换后来源还在）、闲聊无来源（should_retrieve 跳过）、无关内容不展示（低于阈值不给来源）；再加长文本展开、相关度格式、多来源排序等细节。
4. **sources 为什么不能只放在前端内存里？**
   答：刷新就没了。回答落地时数据库存 `reference_sources = [{chunk_id, score}]`，历史接口按 chunk_id 回查 chunk 原文与文件名，才能做到可追溯、也不复制原文。
