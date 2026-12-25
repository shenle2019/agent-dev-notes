# 流式对话全链路：SSE 事件与「无论如何都回写」

## 一句话说清

流式不是「一次性返回改成分批打印」那么简单：**后端得跑一个事件流（start → delta… → done / error），前端边收边拼；而且无论成功还是中途出错，已生成的文本都必须回写数据库。**

## 要解决的问题

1. 流式接口返回的到底是什么？一条消息怎么变成多块？
2. 一次流式对话有哪些事件类型，各自携带什么字段？
3. 生成中途出错，用户已经看到半截，数据库存什么？
4. 流式下怎样把「历史记忆」继续接上？

## 知识地图

```
前端发起请求
   → 后端鉴权 / 参数校验
   → 先把这次提问落库（占位行，拿到 message_id）
   → 取历史（MemoryService）→ 拼链（prompt | llm）
   → StreamingResponse(event_generator(), media_type="text/event-stream")

事件流：
  data: {"type": "start", "message_id": 123}
  data: {"type": "delta", "text": "先看"}
  data: {"type": "delta", "text": "第一步…"}
  ...
  data: {"type": "done", "response_text": "…", "sources": [...]}
  （异常）data: {"type": "error", "message": "..."}
   finally: 把已累计的 response_text 回写该行；成功则追加工作记忆 + 提交画像异步更新

前端：解析 SSE → 追加到当前气泡 → Markdown 渲染（缓存）→ 自动滚动
```

## 核心概念

| 概念 | 说明 |
| --- | --- |
| SSE | Server-Sent Events：HTTP 长连接，服务端以 `data: {...}\n\n` 推送文本事件 |
| `StreamingResponse` | FastAPI 的流式响应类；`media_type="text/event-stream"` |
| `AIMessageChunk` | LangChain 流式返回的增量块，`.content` 是本次新增文本 |
| `_sse_data(payload)` | 把 dict 序列化成一行 SSE 数据帧 |
| 事件四件套 | `start`（message_id）、`delta`（text）、`done`（response_text, sources）、`error`（message） |
| `finally` 回写 | 无论成功失败，占位行最终都写完整结果 |

## 流程与对比

**生成器的骨架（真实代码节选，`app/services/stream_chat_service.py`）**

```python
def event_generator():
    response_text = ""
    error_message = ""
    yield _sse_data({"type": "start", "message_id": row.id})
    try:
        for chunk in chain_with_memory.stream(stream_inputs):
            delta = StreamChatService._extract_text_delta(chunk)
            if not delta:
                continue
            response_text += delta
            yield _sse_data({"type": "delta", "text": delta})
    except Exception as exc:
        error_message = str(exc)
        main_logger.exception("stream_chat failed", exc_info=exc)
    finally:
        row.response_text = response_text
        row.reference_sources = source_refs
        db.add(row); db.commit()
        if response_text and not error_message:
            MemoryService(db).working.append_turn(
                user_id=user_id, session_id=session_id,
                user_msg=request_text, ai_msg=response_text,
            )
            LongTermMemory.submit_profile_update_async(user_id, request_text, profile_context)

    if error_message:
        yield _sse_data({"type": "error", "message": error_message})
    else:
        yield _sse_data({"type": "done", "response_text": response_text, "sources": sources})
```

**流式 vs 非流式**

| 维度 | 非流式 `invoke` | 流式 `stream` |
| --- | --- | --- |
| 首字延迟 | 等全部生成完才看到 | 立刻有字（SSE） |
| 用户体验 | 久等 | 打字机，知道还在生成 |
| 错误处理 | 抛异常 | 异常在流中传递（error 事件） |
| 最终落库 | 拿到完整结果写 | **增量累加，finally 写** |

**历史在流式里怎么接上**：`build_stream_chain_context` 返回 `(chain, stream_inputs)`；stream_inputs 已含 `history`。旧写法还要 `config={"configurable": {"session_id": ...}}`，新写法不需要。

**为什么要「占位行」**：先落库拿到 `message_id`，`start` 事件才能把它告诉前端；前端据此把流式气泡和消息 id 对应，刷新后还能读到。

## 常见误区

- **只有 `if response_text and not error_message:` 才落库**：生成一半失败也要把已有内容写入，否则用户看到的和库里不一致。
- **`delta` 用 `str(chunk)`**：会把元数据一起拼进去；应是 `chunk.content`（`_extract_text_delta` 负责处理 chunk 的形态差异）。
- **在生成器里用同步阻塞的 `time.sleep`**：会卡住整个事件循环，应让下游异步或分线程。
- **忘记 `media_type="text/event-stream"`**：浏览器不会按 SSE 解析。

## 自测（带答案）

1. 一条流式回答可能收到哪些 type 的事件？
   答：`start`、`delta`、`done`、`error`。
2. 为什么要在 `finally` 里回写？
   答：成功、出错、客户端断开都要保证数据库与已展示内容一致。
3. `done` 事件里除了文本还有什么？
   答：`sources`（知识库引用来源），前端可渲染出处。
4. 流式时前端怎么知道这条气泡对应哪条记录？
   答：`start` 事件带 `message_id`。

## 面试题

1. **SSE 和 WebSocket 的区别，流式对话为什么常用 SSE？** 答：SSE 是单向服务端推送、走普通 HTTP、自动重连，正好匹配「一问一答持续输出」；WebSocket 双向、更重。
2. **流式接口半路断线怎么办？** 答：把已生成内容落库，UI 给出重试；重试时防止重复消息（请求 id / 幂等）。
3. **如何避免流式把服务端拖死？** 答：设置生成超时与最大 token，限制并发，及时关闭连接，日志记录耗时与首字延迟。
