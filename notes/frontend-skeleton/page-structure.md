# 关键页面拆解：会话列表、对话区、语音面试、笔记

## 一句话说清

页面拆解的本质是**把界面拆成不同职责的域**：`layout` 管外壳（顶部导航 + 侧栏），`chat` 管会话（消息列表 + 输入框），`history` 管历史会话。每个域再往下拆成组件，组件只做状态和事件的转发，状态集中在页面视图里。

## 要解决的问题

1. 一个"聊天 + 面试 + 笔记"的页面从哪下手拆？
2. 「会话列表 / 对话区 / 语音面试 / 笔记」分别归到哪一层？
3. 组件之间的 props / emit 怎么设计？
4. 拆到什么粒度算正好？

## 知识地图

- 三域拆分：layout / chat / history
- 每个组件的职责与数据流
- 轻量交互清单
- 语音面试与笔记区的结构

## 三域拆分

```text
src/
├── components/
│   ├── layout/
│   │   ├── AppHeader.vue     # 顶部主导航栏
│   │   └── SideBar.vue       # 左侧边栏
│   ├── chat/
│   │   ├── ChatWindow.vue    # 聊天主窗口
│   │   ├── MessageList.vue   # 消息列表
│   │   ├── MessageBubble.vue # 单条消息气泡
│   │   ├── ChatInput.vue     # 聊天输入区
│   │   └── MsgFile.vue       # 附件消息
│   └── history/
│       ├── HistoryList.vue   # 历史会话列表
│       └── HistoryItem.vue   # 单条历史会话
└── views/
    └── InterviewRoom.vue     # 面试间主视图（整合所有组件 + 状态管理）
```

## 组件职责

| 组件 | 职责 | 输入 / 输出 |
| --- | --- | --- |
| `InterviewRoom.vue` | 管 Tab 高亮、会话列表、消息数据、事件分发 | 状态核心 |
| `AppHeader.vue` | Logo、顶部导航、用户菜单 | props: `activeTab`, `tabs`；emit: `tabClick` |
| `SideBar.vue` | 新建会话按钮 + 历史区标题 | props: `sessions`, `activeSessionId`；emit: `createSession`/`sessionClick`/`editSession`/`removeSession` |
| `ChatWindow.vue` | 组合消息区与输入区 | props: `messages` 等；emit: `send`/`attach`/`loadMore` |
| `MessageList.vue` | 渲染消息集合，监听变化自动滚底 | props: `messages` |
| `MessageBubble.vue` | 单条气泡，区分用户与 AI 样式 | props: `message` |
| `ChatInput.vue` | 输入框、附件按钮、发送按钮 | emit: `send`/`attach` |
| `HistoryList.vue` / `HistoryItem.vue` | 历史会话集合与单条项 | props: `sessions`、激活态 |

## 数据流

```text
InterviewRoom（状态唯一来源）
  ├─ AppHeader      props: activeTab, tabs   ← emit: tabClick
  ├─ SideBar        props: sessions          ← emit: createSession / sessionClick
  │    └─ HistoryList
  │         └─ HistoryItem
  └─ ChatWindow     props: messages          ← emit: send / attach
       ├─ MessageList → MessageBubble
       └─ ChatInput
```

状态只放在 `InterviewRoom`，下层组件**只接 props、只发 emit**，这是最省心的拆法。

## 轻量交互清单

- 顶部 Tab 点击切换并高亮
- 左侧历史会话切换高亮
- 新建会话并自动激活
- 输入区回车 / 点击发送 → 立即追加用户消息 → 模拟 AI 回复
- 消息列表新增内容后自动滚动到底部

## 语音面试与笔记

- **语音面试区**：按"开始 -> 录音 -> 实时转写 -> 结束 -> 复盘"设计，状态机比普通对话多一个"录音中"。
- **笔记区**：左侧笔记列表、右侧富文本编辑器，保存时用章节化结构（标题 + 要点）而不是大段文本。

## 常见误区

- 组件太小（一个按钮一个文件）或太大（一个文件全包），职责不清。
- 状态散落：父子组件各自维护一份会话列表，切换时不同步。
- 子组件直接改 props 或直接调接口，绕过了数据流。
- 接口字段直接塞进模板，没有统一的类型定义。

## 自测（带答案）

1. **为什么按 layout / chat / history 三域拆？** 布局外壳、会话内容、历史列表变化原因不同，分开改互不影响。
2. **为什么状态放页面视图而不是每个组件里？** 多个组件要共享同一份会话/消息状态，集中后不会出现"两个列表不一致"。
3. **`ChatInput` 应该知道 AI 回复吗？** 不应该，它只负责把 `send` emit 出去，回复由上层处理。

## 面试题

- Q：页面拆组件的判断标准是什么？ A：按职责和变化频率拆；同一块数据被多处使用时把状态上提，纯展示的往下拆。
- Q：子组件如何与父组件通信？ A：props 向下传数据，emit 向上抛事件；复杂共享状态用 store / composable。
