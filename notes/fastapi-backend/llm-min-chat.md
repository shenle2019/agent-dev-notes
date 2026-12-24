# 接入大模型做最小聊天：OpenAI 兼容 + SSE 流式

## 一句话说清

国内主流大模型都提供 **OpenAI 兼容的 `/chat/completions`** 接口——换 `base_url` 和 `model` 就能用同一套 SDK。想让回复像打字机一样流出来，就用 `stream=True` 请求，后端把增量转成 **SSE（Server-Sent Events）** 推给前端。

## 要解决的问题

1. FastAPI 里怎么调大模型？必须用官方 SDK 吗？
2. 为什么用户等 10 秒看不到字很难受？怎么流式输出？
3. 流式响应在 HTTP 层长什么样？前端怎么收？
4. 模型报错/超时/被限流，接口该怎么返回？
5. 怎么让模型带上业务上下文与历史对话？

## 知识地图

- 最小调用：OpenAI SDK 或 `httpx` 直连
- 关键参数：model / messages / temperature / max_tokens
- 流式：`stream=True` → SSE → `StreamingResponse`
- 事件协议（start / delta / error / done）
- 上下文：system prompt + 历史消息 + RAG
- 失败处理与降级

## 最小调用（SDK）

```python
# pip install openai
from openai import OpenAI

client = OpenAI(api_key=os.environ["DEEPSEEK_API_KEY"],
                base_url="https://api.deepseek.com")

resp = client.chat.completions.create(
    model="deepseek-chat",
    messages=[
        {"role": "system", "content": "你是一个乐于助人的助手。"},
        {"role": "user", "content": "用一句话解释什么是 REST。"},
    ],
    temperature=0.7,
    max_tokens=1024,
)
print(resp.choices[0].message.content)
```

```python
# 流式：拿到的是「增量块」
stream = client.chat.completions.create(model="deepseek-chat", messages=messages, stream=True)
for chunk in stream:
    delta = chunk.choices[0].delta.content
    if delta:
        print(delta, end="", flush=True)       # 打字机效果
```

- `messages` 是角色数组：`system`（设定）→ `user` → `assistant`（上一轮）→ `user`。
- `temperature` 越低越稳（0–0.3 取结构化输出），越高越发散（0.7+ 创作）。
- `max_tokens` 限制单次回复长度；没传可能按模型默认上限，费用不可控。
- 兼容接口的 `base_url` 常见：DeepSeek `https://api.deepseek.com`，通义 `https://dashscope.aliyuncs.com/compatible-mode/v1`，OpenAI 默认 `https://api.openai.com/v1`。

## 不装 SDK 也能调（httpx）

```python
import httpx

resp = httpx.post(
    f"{base_url}/chat/completions",
    headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
    json={"model": "deepseek-chat", "messages": messages, "temperature": 0.7},
    timeout=60,
)
data = resp.json()
text = data["choices"][0]["message"]["content"]
```

- 不装 SDK 省依赖；但重试、超时、流式解析都要自己写，项目里直接用 SDK 更好。
- 错误要区分：401 是 key 不对，429 是限流/余额，5xx 是上游故障，超时是网络。

## 项目里的封装

```python
# app/agent/llm.py
from langchain_openai import ChatOpenAI

def _build_deepseek_chat() -> ChatOpenAI:
    return ChatOpenAI(
        model=settings.deepseek_model,          # deepseek-chat
        api_key=settings.deepseek_api_key,
        base_url=settings.deepseek_base_url,    # https://api.deepseek.com
        temperature=settings.deepseek_temperature,   # 0.7
        max_tokens=settings.deepseek_max_tokens,     # 1024
        streaming=True,
    )

_PROVIDER_FACTORIES = {"deepseek": _build_deepseek_chat}

def get_chat_model(provider: str = "deepseek") -> ChatOpenAI:
    ...
```

- 配置全部来自 `Settings`（环境变量），不写死在代码里。
- `provider` 工厂函数：换模型只需加一个分支，调用方不变。
- `streaming=True` 打开后，`chain.stream(...)` 会逐块产出。

## 流式响应：SSE + StreamingResponse

```python
# app/services/stream_chat_service.py
import json
from fastapi.responses import StreamingResponse

def _sse_data(payload: dict) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"     # 注意两个换行

@classmethod
def stream_chat(cls, db, user, message_id, ...):
    async def event_generator():
        yield _sse_data({"type": "start", "message_id": message_id})
        try:
            for chunk in chain_with_memory.stream(stream_inputs):
                delta = chunk.content
                if delta:
                    yield _sse_data({"type": "delta", "text": delta})
        except Exception as exc:
            yield _sse_data({"type": "error", "message": "生成失败，请稍后重试"})
            return
        yield _sse_data({"type": "done", "response_text": full_text, "sources": sources})
    return StreamingResponse(event_generator(), media_type="text/event-stream")
```

- `media_type="text/event-stream"` 必须有；每个事件格式是 `data: <json>\n\n`（**空行**结束一个事件）。
- 先 `yield` 一个 `start` 事件（带 `message_id`），再逐 `delta`，最后 `done`；出错发 `error` 事件后停止。
- 先把 `ChatMessage` 占位行写库（status=0），流结束后更新最终文本与状态；这样前端断线也能查到历史。
- 生成器里所有异常都要自己 try，**响应头已发出后不能再抛 HTTPException**，只能发 error 事件。

前端接收：

```js
const resp = await fetch("/api/chat/stream", {method: "POST", headers: {...}, body: JSON.stringify({session_id, message})});
const reader = resp.body.getReader();
const decoder = new TextDecoder();
let buf = "";
while (true) {
  const {value, done} = await reader.read();
  if (done) break;
  buf += decoder.decode(value, {stream: true});
  const parts = buf.split("\n\n"); buf = parts.pop();
  for (const part of parts) {
    if (!part.startsWith("data: ")) continue;
    const evt = JSON.parse(part.slice(6));
    if (evt.type === "delta") appendText(evt.text);
    if (evt.type === "done") finish(evt);
  }
}
```

- 流式数据是「任意切分的字节块」，必须自己缓冲按 `\n\n` 切事件，别把每个 chunk 当一条 JSON。

## 带上下文：system prompt + 历史 + RAG

```python
messages = [
    {"role": "system", "content": "你是面试官助手，回答不超过 200 字。"},
    *history,                       # 最近 N 条对话（裁剪窗口）
    {"role": "user", "content": question},
]
```

- 每轮把历史消息一起传（模型无状态）；长对话要裁剪（保留最近 N 轮）或摘要。
- 需要「根据我的资料回答」→ 先检索知识库，把命中的片段塞进 system/user 上下文（RAG）。
- 记得把模型的回答也写入历史，否则下一轮它不记得自己说过什么。

## 常见误区

- **api key 写进代码 / 前端**：必须放服务端环境变量；前端直连等于公开 key。
- **非流式还等全部生成**：用户以为卡死；能流则流。
- **不设 `max_tokens` / 超时**：生成停不下来、费用不可控。
- **流式里还用 `return json(...)`**：必须是 `StreamingResponse` 或等价对象。
- **把上游异常原样返回前端**：可能泄露 key/内部堆栈，统一包装成「生成失败，请稍后重试」。
- **忽略上下文窗口**：历史越攒越长最后超限，要裁剪或摘要。

## 自测（带答案）

1. **为什么 DeepSeek 可以用 OpenAI 的 SDK？** 它兼容 OpenAI 的 `/chat/completions` 协议，只要改 base_url 和 model。
2. **SSE 的事件分隔符是什么？** 空行（`\n\n`），每行以 `data: ` 开头。
3. **流式响应里发生异常怎么办？** 发一个 error 事件并结束；因为响应头已发出，不能再返回 HTTP 错误码。
4. **`temperature` 和 `max_tokens` 分别控制什么？** 随机性/发散度与单次回复最大长度。
5. **怎么让模型记住上一轮？** 把历史消息作为一个 messages 数组一起传入（模型无状态）。

## 面试题

- Q：FastAPI 怎么实现流式输出？ A：返回 `StreamingResponse(生成器, media_type="text/event-stream")`，或 `EventSourceResponse`；生成器 yield 字符串/字节。
- Q：SSE 和 WebSocket 的区别/怎么选？ A：SSE 是单向下行（服务端→浏览器），基于 HTTP、自动重连、实现简单，适合 token 流式输出；WebSocket 双向实时，适合聊天/协同。
