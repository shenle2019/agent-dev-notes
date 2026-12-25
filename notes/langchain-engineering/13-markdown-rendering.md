# AI 对话里的 Markdown 渲染：MarkdownIt 管结构，Prism 管高亮

## 一句话说清

模型的输出是 Markdown 文本，要变成能看的 HTML：**MarkdownIt 解析结构（段落、列表、表格），Prism 给代码上色；再加一层缓存，让流式更新时不重复解析几十条旧消息。**

## 要解决的问题

1. 大模型返回的 Markdown 怎么安全地变成网页 HTML？
2. 代码块高亮为什么会出现「一刷新就红屏」的崩溃风险，怎么兜底？
3. 流式输出时每条消息都在变，每次都重新解析会不会卡？
4. `html: true` 打开后有没有 XSS 风险？

## 知识地图

```
messages（text: markdown）
   └ MessageBubble：computed → renderMarkdownCached(text, message.id)
                              │
                    md = new MarkdownIt({ html, linkify, typographer, breaks, highlight })
                              │
                     代码块 → Prism.highlight(str, grammar, lang)
                                ├─ 成功 → <pre class="code-block" data-lang><code>…</code></pre>
                                └─ 失败 → md.utils.escapeHtml(str) 降级（绝不抛异常）
                              │
                     htmlCache: Map<key, html>，超过 MAX_CACHE=200 删最早插入的
                              │
                     v-html="markdownHtml"（.markdown-body 全局样式）
```

## 核心概念

| 概念 | 说明 |
| --- | --- |
| MarkdownIt | Markdown → HTML 解析器；可配置规则、自定义渲染函数 |
| Prism | 语法高亮库；按语言导入语法包（`prism-python` 等） |
| `highlight(str, lang)` 选项 | 自定义代码块高亮，返回 HTML 字符串 |
| `fence` 渲染规则 | 代码块渲染入口，可重写以统一包裹结构 |
| `escapeHtml` | 把 `< > &` 转义成实体，防 XSS |
| `MAX_CACHE = 200` | 渲染结果缓存条数上限（FIFO 淘汰） |
| `renderMarkdownCached(text, cacheKey?)` | 带缓存的渲染入口；key = `cacheKey::text` 或纯 text |

## 流程与对比

**真实实现（`agent-frontend-project/src/utils/markdownUtil.ts`）**

```ts
const md = new MarkdownIt({
  html: true, xhtmlOut: false, breaks: true, langPrefix: 'language-',
  linkify: true, typographer: true,
  highlight(str, lang) {
    const language = lang && Prism.languages[lang] ? lang : 'plaintext'
    try {
      const grammar = Prism.languages[language]
      if (!grammar) throw new Error('未找到对应的 Prism 语法高亮支持')
      const html = Prism.highlight(str, grammar as Prism.Grammar, language)
      return `<pre class="code-block" data-lang="${language}"><code class="language-${language}">${html}</code></pre>`
    } catch {
      const html = md.utils.escapeHtml(str)
      return `<pre class="code-block" data-lang="plaintext"><code class="language-plaintext">${html}</code></pre>`
    }
  }
})
```

```ts
const MAX_CACHE = 200
const htmlCache = new Map<string, string>()
export function renderMarkdownCached(text: string, cacheKey?: string): string {
  if (!text) return ''
  const key = cacheKey ? `${cacheKey}::${text}` : text
  const hit = htmlCache.get(key); if (hit !== undefined) return hit
  const html = md.render(text); htmlCache.set(key, html)
  if (htmlCache.size > MAX_CACHE) { const k = htmlCache.keys().next().value; if (k) htmlCache.delete(k) }
  return html
}
```

`MessageBubble.vue` 里：`const markdownHtml = computed(() => renderMarkdownCached(props.message.text, props.message.id))`，模板里 `<div class="markdown-body" v-html="markdownHtml" />`。

**为什么这么设计**

| 决策 | 理由 |
| --- | --- |
| 按需导入 `prismjs/components/prism-*` + 主题 css | 少打包体积；语言不认识时回退 plaintext |
| `try/catch` 包住高亮 | 语法包缺失或高亮失败不能拖垮整条消息 |
| 缓存以「message.id + 全文」为 key | 流式更新时最后一条每次都变（未命中），旧消息重复渲染命中缓存 |
| `MAX_CACHE=200` + FIFO | 防 Map 无限涨；Map 插入顺序天然是队列 |
| 渲染在 `computed` 里 | text 变了才重算 |

## 常见误区

- **用 `v-html` 却没考虑内容来自模型**：模型输出（或它抓来的网页）可能带 `<script>`、`onerror=`、`javascript:` 链接。`html: true` 还会放行原始 HTML。真实产品应关闭 `html` 或渲染前过 DOMPurify。
- **高亮失败直接抛**：Uncaught 会让整个 Vue 组件渲染报错（最坏白屏）；一定要 try/catch 降级。
- **无缓存，每条消息每次依赖变化都重解析**：长对话/长文本会卡。
- **把 `breaks: true` 当默认**：它把单个换行变 `<br>`，对聊天文本友好，但严格 Markdown 语义不同。

## 自测（带答案）

1. MarkdownIt 和 Prism 各自负责什么？
   答：MarkdownIt 把 Markdown 解析成 HTML 结构；Prism 给代码块加高亮标签。
2. 高亮失败时回退到什么？
   答：`md.utils.escapeHtml(str)`，包进 plaintext 代码块。
3. 缓存 key 是怎么构成的，为什么带上 message.id？
   答：`id::text`；同一个 id 的文本变了 key 就变，旧消息内容未变则复用缓存。
4. `html: true` 有什么风险？
   答：允许把原始 HTML 插进渲染结果，配合 v-html 会有 XSS 面；要消毒或关闭。

## 面试题

1. **流式 Markdown 渲染怎么做性能优化？** 答：只重渲染变化的那条（computed + key 含 id 和文本）；旧消息走缓存；缓存放内存并限容。
2. **Markdown 渲染如何防 XSS？** 答：转义代码块、对最终 HTML 做白名单消毒（DOMPurify），或禁用原始 HTML。
3. **为什么把渲染封装成 tool 层而不是写在组件里？** 答：单一职责、跨组件复用、便于单测与替换渲染库。
