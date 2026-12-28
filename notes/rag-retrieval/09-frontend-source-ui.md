# 前端溯源：参考了 N 个知识片段

## 一句话说清

答案下面有一个可折叠的「参考了 N 个知识片段」，每条显示文件名与相关度百分比，点开能看到命中片段原文——这就是 RAG 的「可追溯」在界面上的落点。

## 要解决的问题

1. 前端怎么知道这一轮命中了哪些来源？
2. 「相关度 82%」怎么从 score 算来？
3. 来源是默认展开还是折叠？
4. 刷新页面后来源还在吗？
5. 多个会话来回切，来源会不会串？

## 知识地图

```
streamChat onEvent:
  delta → pending.appendDelta(event.text)
  done  → pending.finish(event.response_text, event.sources)
              ↓
        message.sources = sources
              ↓
MessageBubble.vue
  <details class="source-collapse">
     <summary>参考了 N 个知识片段</summary>
     📄 file_name  相关度 formatScore(score) = Math.round(score*100)%
     <p>{{ source.text }}</p>
  </details>
```

## 核心概念

| 前端概念 | 说明 |
| --- | --- |
| `KnowledgeSource` | `{ file_name; score; chunk_index?; resource_id?; text?; text_preview? }` |
| `formatScore` | `${Math.round(score * 100)}%`（0.82 → 82%） |
| `<details>/<summary>` | 原生折叠组件，默认收起 |
| `sources` 入 message | `useSessionStreamSender` 收到 done 时写进消息 |
| 历史回显 | 后端 `_build_reference_sources` 补全后随消息列表返回 |

## 流程与对比

**来源数据的三个来源**：
1. 本轮 SSE `done` 里的 `event.sources` → 直接写进当前消息（立即可见）；
2. 历史接口返回的消息 → 后端已用 chunk_id 回查补全；
3. 只存了 `chunk_id + score` 的地方 → 由后端回查补全。

**展示的层级**：折叠标题「参考了 N 个知识片段」→ 每条的 `📄 file_name` + `相关度 XX%` → 正文（长文可展开/收起）。有 `score` 才显示百分比；无 `text` 时显示占位。

**防串流**：`useSessionStreamSender` 用 `requestEpoch` 标记当前请求，旧请求的回调（delta/done）发现 epoch 不符就丢弃——切会话时旧流不会写进新会话；done 的 `finish` 只在 sessionId 仍一致时执行。

## 常见误区

- **把 score 当百分比直接显示**：0.82 要 ×100 才是 82%。
- **只显示文件名**：用户无法判断可信度；要同时给分数。
- **不展示原文**：可追溯要能点到原始片段。
- **靠前端自己拼来源**：历史回显以后端回查为准。
- **切会话时不丢弃旧流**：旧请求的 delta 会串到新会话（代码用 epoch 防）。

## 自测（带答案）

1. 前端在哪一刻拿到 sources？
   答：SSE `done` 事件（`pending.finish(event.response_text, event.sources)`）。
2. `formatScore` 怎么算？
   答：`Math.round(score * 100) + '%'`。
3. 刷新后来源还能看到吗？
   答：能，后端 `_build_reference_sources` 按 chunk_id 回查补全。
4. `requestEpoch` 防的是什么？
   答：切会话或新一轮请求时，旧请求的回调不该写进当前消息。

## 面试题

1. **前端怎么实现答案溯源？**
   答：done 事件带 sources 数组（文件名、分数、原文）→ 写进消息 → 折叠面板列出；历史回显由后端按 chunk_id 回查补全。
2. **相关度分数怎么展示？**
   答：余弦相似度 0–1 乘 100 四舍五入成百分比；分批标注来源序号，避免与正文引用混淆。
3. **多会话并发时怎么防止旧流污染？**
   答：每次发送记录 epoch，回调里比对当前 epoch 与 sessionId，不一致就忽略。
