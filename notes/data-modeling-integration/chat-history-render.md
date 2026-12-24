# 聊天记录回显：加载顺序、滚动分页与二次排序

## 一句话说清

后端一页返回的是一组**问答记录**，前端要做三件事：把每条记录拆成 user + assistant 两个气泡、**按 `createdAt` 强制二次排序**、在滚动到顶部时加载更早的一页并补回滚动位置。

## 要解决的问题

1. 刷新页面后聊天记录怎么加载回来？
2. 后端一页给的是「问答对」，界面上要显示两条气泡，怎么拆？
3. 用户往上翻，怎么加载更早的消息？为什么列表会「跳」？
4. 后端已排好序，前端为什么还要再排一次？
5. 流式回答时先显示到哪、结束后怎么对齐服务端？

## 知识地图

- 状态：`sessionMessages = ref<Record<string, UiMessage[]>>({})`（按 sessionId 缓存）
- 映射：`mapRecordsToUiMessages(records)` → `flatMap` 成两条 `UiMessage`
- 排序：`[...records].sort((a, b) => a.created_at - b.created_at)`
- 分页：`loadMessages(reset)` → `messagePage` / `messageHasMore` / `messageLoading`
- 滚动：`MessageList.vue` 的 `onScroll` + `pendingTopCompensation`
- 流式：`useSessionStreamSender({ createPending, syncAfterDone, ... })`

## 映射：一条记录 → 两个气泡

```ts
const mapRecordsToUiMessages = (records: SessionRecord[]): UiMessage[] =>
  [...records]
    .sort((a, b) => a.created_at - b.created_at)
    .flatMap((item) => [
      { id: `${item.id}-req`, role: 'user', text: item.request_text,
        createdAt: item.created_at, segments: item.request_segments },
      { id: `${item.id}-resp`, role: 'assistant', text: item.response_text,
        createdAt: item.created_at, segments: item.response_segments,
        requestId: item.request_id, responsePayload: item.response_payload,
        sources: item.sources, status: item.status, interviewId: item.interview_id },
    ])
```

- 一条记录拼两个气泡，`id` 用 `-req` / `-resp` 后缀保证唯一（`:key` 稳定）。
- **前端拿到数据后强制按 `createdAt` 排一次**——不信后端一定排好，也不信自己的 push 顺序。
- assistant 气泡带上 `status` / `interviewId` / `sources`，渲染层据此显示面试卡片和引用。

## 分页加载

```ts
const loadMessages = async (reset = false) => {
  if (messageLoading.value) return
  if (reset) { messagePage.value = 1; messageHasMore.value = true; ...清空该会话缓存 }
  else if (!messageHasMore.value) return
  const data = await getSessionMessages(sessionId, {
    page: messagePage.value, page_size: messagePageSize, session_model: SESSION_MODEL,
  })
  const next = mapRecordsToUiMessages(data.messages)
  sessionMessages[key].value = [...prev, ...next]   // 旧消息 prepend 到前面
  messageHasMore.value = data.has_more
  thePage += 1
}
```

- **加载锁**：`messageLoading` / `messageLoadingMore` 任一为真就不再发请求（防重复触发）。
- 初始进入会话：`loadMessages(true)` → 拿最新的 20 条。
- 滚动到顶部：发 `loadMore` 事件 → 不带 reset 再调一次 → 拿更早的 20 条，`prepend` 到数组前面。

## 滚动加载：MessageList.vue

```ts
const onScroll = () => {
  if (!listRef.value) return
  if (!props.hasMore || props.loadingMore) return
  if (listRef.value.scrollTop > 100) return        // 距顶 100px 内才触发
  pendingTopCompensation.value = {
    scrollTop: listRef.value.scrollTop, scrollHeight: listRef.value.scrollHeight,
  }
  requestedDuringLoading.value = true
  emit('loadMore')
}
```

加载完成后（`watch(messages.length)`）：

```ts
const delta = listRef.value.scrollHeight - scrollHeight   // 新高度 - 旧高度
listRef.value.scrollTop = scrollTop + delta               // 补回位置，视觉不跳
```

- 插入旧消息会让**总高度变高**，若 `scrollTop` 不变，用户看到的还是同一段（但视口内容整体被推下）。
- 高度补偿 = 把 `scrollTop` 加上新增的高度差，看起来内容「原地不动」。
- 没有待补偿状态时（比如新消息进来），`scrollToBottom()` 滚到底。

## 流式对话时的临时消息

- 发送时 `createPending` 先往当前会话 push 两条**临时**消息（user 文本 + 一个空 assistant），界面立即出现。
- 流式 `appendDelta` 逐字追加。
- 结束后 `finish(fullText, sources)` 用服务端完整文本兜底；`syncAfterDone` 若仍是当前会话则 `loadMessages(true)` 用服务端数据整体重载。

| 时机 | 界面上是什么 |
| --- | --- |
| 刚点发送 | 用户气泡 + 空的助手气泡 |
| 流式输出中 | 助手气泡里的文字逐渐变长 |
| 流结束 | 用完整文本替换；随后重载最新一页 |
| 中途切走会话 | `stopActiveStream`，不把别处的流写进当前会话 |

## 常见误区

- **误区：以为后端排好序，前端不用排。** append/prepend 混着来，顺序一定会乱；用 `computed` 或映射时统一排。
- **误区：滚动监听不设条件。** 每个 scroll 事件都请求会打爆接口；要有 `hasMore`、`loading` 和阈值三重判断。
- **误区：加载旧消息后不管滚动位置。** 列表会「跳」到另一处，用户以为消息没了。
- **误区：一个全局的消息数组给所有会话用。** 切会话会串数据；按 sessionId 做 key 缓存。

## 自测（带答案）

1. 为什么后端返回的 20 条记录，界面会有 40 个气泡？—— 每条记录 map 成 user + assistant 两条 `UiMessage`。
2. 为什么前端拿到数据后还要再按 `createdAt` 排序？—— 分页 prepend 和流式 push 混用会打乱顺序，强制排序保证稳定。
3. 滚动到离顶部多少触发加载？—— 100px 以内（`scrollTop > 100` 就返回）。
4. 高度补偿的公式？—— `scrollTop = 旧 scrollTop + (新 scrollHeight - 旧 scrollHeight)`。
5. 流式结束后为什么要 `loadMessages(true)`？—— 用服务端落库后的完整数据对齐界面，包括 sources、interview_id 等字段。

## 面试题

**Q：长列表滚动加载，怎么防止重复请求？**
A：条件守卫（`hasMore` 为假、`loadingMore` 为真都不触发）+ `requestedDuringLoading` 标志位 + 距顶阈值；三者结合可覆盖滚动事件高频触发。

**Q：聊天窗口向上翻历史，为什么要做滚动高度补偿？**
A：在顶部插入旧消息会让内容整体下移；不补偿会看到画面「跳」到新的位置。补偿新增高度让用户看到的内容位置保持稳定。
