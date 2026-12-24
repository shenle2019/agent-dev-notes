# 前后端联调：接口对得上，才算通

## 一句话说清

联调不是「能发出请求」，而是**字段、状态码、鉴权、分页语义**四处对齐：前端用统一的 axios 实例带 token，401 自动刷新并重放，接口返回值与 TypeScript 类型一一对应。

## 要解决的问题

1. 前端怎么知道后端地址？
2. 每个接口都要手动加 `Authorization` 头吗？
3. access_token 过期了，用户正操作一半，怎么无感续上？
4. 后端返回 `{code, message, data}`，前端在哪里统一判断成功失败？
5. 联调时常见「请求发出去了没反应」从哪查？

## 知识地图

- baseURL：`import.meta.env.VITE_API_BASE_URL`
- 两个 axios 实例：`api`（业务）+ `refreshClient`（刷新，避免拦截器递归）
- 请求拦截：注入 `Authorization: Bearer <access_token>`
- 响应拦截：`code !== 0` → 提示 + reject；HTTP 状态码统一提示
- 401 → refresh token → 挂起队列 → 重放原请求
- 类型：`types/chat.ts` 与后端 Pydantic schema 对齐

## 两个 axios 实例

```ts
const api = axios.create({ baseURL, timeout: 30000, headers: { 'Content-Type': 'application/json' } })
const refreshClient = axios.create({ baseURL, timeout: 30000 })   // 不带拦截器
```

- 业务接口都走 `api`；刷新 token 的请求走 `refreshClient`，**否则刷新接口自己 401 又会触发刷新，无限递归**。

## 请求拦截：统一带 token

```ts
api.interceptors.request.use((config) => {
  const token = getAccessToken()
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})
```

- token 存 `token.ts` 的存取函数里（localStorage 等）；接口层永远不需要手写头。

## 响应拦截：两层判断

```ts
api.interceptors.response.use(
  (response) => {
    const { code, message } = response.data as ApiResponse<unknown>
    if (typeof code === 'number' && code !== 0) {
      ElMessage.error(message || '请求失败')
      return Promise.reject(new Error(message || '请求失败'))
    }
    return response
  },
  async (error: AxiosError) => { ... }
)
```

- **业务码**：HTTP 200 但 `code !== 0`（例如「会话不存在」）→ 也要 reject，不能当成功。
- **HTTP 状态码**：400 参数错误、403 无权限、404 资源不存在、409 冲突、422 校验失败、500 系统异常，各自 `ElMessage.error`。

## 401：自动刷新 + 挂起队列

```
请求 A 返回 401
  ├─ 没有 refresh_token → 清本地 → 跳 /login
  ├─ 已在刷新中 → 把 A 压进 pendingQueue，等新 token 后重放
  └─ 不是重试过的请求 → 标记 _retry = true → POST /auth/refresh
        ├─ 成功：setTokens(data)、flushPending(newToken)、用新 token 重放 A
        └─ 失败：clearTokens()、flushPending(undefined)、跳 /login
```

- 刷新请求体字段是 `'refresh token'`（带空格，按接口文档）。
- 刷新成功后响应里必须有 `access_token` 和 `refresh_token`，两者缺一都当失败处理。
- `finally { isRefreshing = false }`：防止状态卡死。
- `_retry` 标记防止「刷新成功但接口仍 401」时死循环。

## 类型对齐：前端 types 就是后端的翻译

| 后端（Pydantic） | 前端（TS） |
| --- | --- |
| `SessionItem(id, session_model, title, created_at)` | `SessionItem` 同名字段 |
| `ChatMessageItem` | `SessionRecord`（含 `request_segments` 等） |
| `InterviewDetailResponse` | `InterviewDetail` |
| `SessionMessagesResponse{session_id,page,page_size,has_more,messages}` | 同名 |

- TS 的 `MessageSegment.type` 是 `'file' | 'image' | 'audio'`，对应后端 `_build_segments` 的过滤集合。
- 字段名要一模一样：后端返回 `has_more`，前端就别写 `hasMore`（除非在边界处改名）。

## API 模块化

`api/chat.ts` 里每个函数一个请求：

| 函数 | 请求 |
| --- | --- |
| `getSessions` | `GET /sessions?page&page_size&session_model` |
| `createSession` | `POST /sessions` |
| `updateSessionTitle` | `PUT /sessions/{id}?session_model=` |
| `deleteSession` | `DELETE /sessions/{id}?session_model=` |
| `getSessionMessages` | `GET /sessions/{id}/messages?...` |
| `getInterviewDetail` | `GET /interviews/{id}` |

- 统一 `const { data: { data } } = await api.get<ApiResponse<T>>(...)`，把 `ApiResponse` 外层剥掉只返回业务数据。

## 联调排查清单

| 现象 | 先查什么 |
| --- | --- |
| 请求没发出去 | `VITE_API_BASE_URL` 是否配置、Vite 代理、控制台 Network |
| 401 | token 是否过期、refresh 是否成功、`refresh token` 字段拼写 |
| 422 | 请求体字段名/类型与 Pydantic schema 是否一致 |
| 404 | 是资源不存在还是缺 `session_model` 查询参数 |
| 数据不对 | 对比后端 response 与前端类型；是否把 `data.data` 取错层 |
| 返回成功但无内容 | 是否 `code !== 0` 被拦截器吞了 |

## 常见误区

- **误区：刷新 token 也走带拦截器的实例。** 401 会触发刷新 → 又 401 → 递归。
- **误区：只有一个「刷新中」标志，不排队。** 并发多个 401 会同时刷新；必须用队列挂起后重放。
- **误区：响应只判 HTTP 状态。** 后端业务错误可能是 HTTP 200 + `code != 0`。
- **误区：TS 类型随便写。** 字段名拼错时运行时不报错，页面只是空白——类型对齐是第一道防线。

## 自测（带答案）

1. 为什么要有 `refreshClient` 这个独立实例？—— 避免刷新接口 401 时又被拦截器触发刷新，造成递归。
2. 401 后，正在并发请求的多个接口怎么处理？—— 压入 `pendingQueue`，等刷新成功拿到新 token 后用新 token 重放。
3. 业务错误和 HTTP 错误分别是哪层判断？—— 业务错误在响应成功回调里查 `code !== 0`；HTTP 错误在 error 回调里看 `status`。
4. 前端怎么知道后端地址？—— `import.meta.env.VITE_API_BASE_URL`。
5. 联调时 422 说明什么？—— 请求参数校验失败，通常是字段名/类型与后端 schema 不一致。

## 面试题

**Q：如何实现「token 过期无感刷新」？**
A：请求拦截注入 token；响应 401 时若已有 refresh 流程则把请求入队等待；否则标记重试、用独立客户端调刷新接口；成功后更新 token、重放队列、重试原请求；失败则清 token 跳登录。关键点是「队列 + 只刷新一次 + 防重试死循环」。

**Q：前端联调遇到「接口返回 200 但页面没数据」，你怎么排查？**
A：先看 Network 里的响应体（是否 `data` 嵌套层数不对、字段名不同）；再看响应拦截是否因 `code !== 0` 被 reject；再看组件状态是否被正确赋值；最后看渲染条件（v-if 是否吃掉）。
