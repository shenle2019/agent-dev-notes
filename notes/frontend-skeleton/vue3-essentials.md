# Vue 3.5 入门：先记完这三层

## 一句话说清

写 Vue 只需要记三层：**数据用 `ref`、模板用 `{{}}` / `v-for` / `v-model`、组件间用 `props` / `emit`**。三层清楚了，再加 `computed` 与生命周期，就能把整个前端页面撑起来。

## 要解决的问题

1. Vue 解决什么问题、要前置哪些知识？
2. 响应式数据、模板语法、组件通信分别怎么写？
3. `computed`、`watch` 和生命周期什么时候用？
4. 为什么用渐进式路径（TodoList）学而不是看完所有 API？

## 知识地图

- Vue 是什么 + 前置（HTML / CSS / JS）
- 三个核心特性：组件化、响应式、组合式 API
- 响应式数据：`ref` / `reactive`
- 模板语法：`{{}}` / `v-for` / `v-model` / `v-if`
- 组件通信：`props` / `emit`
- `computed` / `watch` / 生命周期
- 组合式 API 的组织方式

## 前置知识

| 层 | 要会什么 |
| --- | --- |
| HTML | 常用标签，搭页面骨架 |
| CSS | 类选择器与基础样式，控制外观 |
| JavaScript | 数据类型、函数、数组、对象、基础事件 |

## Vue 的三个核心特性

- **组件化**：把界面拆成可复用组件，提升效率与可维护性
- **响应式**：数据驱动视图，数据变了 DOM 自动更新
- **组合式 API**：用函数组织逻辑，便于复用和扩展

## 响应式数据

```js
import { ref, reactive } from 'vue'

const count = ref(0)          // 基本类型，模板里自动解包
const list = reactive([])     // 对象 / 数组
```

- `ref` 适合单值；读写用 `.value`，模板里自动解包
- `reactive` 适合对象和数组，直接读写属性
- 解构 `reactive` 对象会丢响应性，用 `toRefs`

## 模板语法

| 写法 | 作用 |
| --- | --- |
| `{{ msg }}` | 插值，显示数据 |
| `v-for="item in list"` | 循环渲染，记得配 `:key` |
| `v-model="text"` | 双向绑定表单 |
| `v-if` / `v-show` | 条件显示 |
| `@click="fn"` | 绑定事件 |

## 组件通信

```text
父组件 ──props（数据向下）──▶ 子组件
父组件 ◀──emit（事件向上）── 子组件
```

- 父传子：`props` 声明后直接使用
- 子传父：`emit('事件名', 载荷)`
- 兄弟共享：状态提到最近的父组件，或放进 composable

## computed / watch / 生命周期

- `computed`：依赖变化自动重算，用来做派生数据
- `watch`：监听某个值变化后执行副作用（请求、存储）
- 生命周期：`onMounted` 里发请求、注册事件；`onUnmounted` 清理
- 副作用依赖放在 `computed` / `watch` 里，不要写在模板里

## 为什么用渐进式路径学

- 路线：响应式数据 → TodoList 基础版 → 进阶版 → 完整版
- 每阶段只新增 1–2 个核心知识点，后阶段基于前阶段迭代
- 代码可独立运行，反馈快，不必先学会全部 API 再动手

## 常见误区

- `ref` 在脚本里忘了 `.value`。
- `v-for` 不写 `:key`，列表更新错位。
- 用 `reactive` 解构后改值，界面不更新。
- 在模板里做重计算或发请求，应该放 `computed` / `watch`。

## 自测（带答案）

1. **`ref` 和 `reactive` 的区别？** `ref` 可包基本类型，脚本里用 `.value`；`reactive` 只能包对象/数组，直接访问属性。
2. **为什么 `v-for` 要 `:key`？** 让 Vue 能精确复用已有 DOM，否则更新时容易错位。
3. **`computed` 和 `watch` 分别什么时候用？** 需要"由已有数据算出新数据"用 `computed`；需要在变化后执行动作（请求、写存储）用 `watch`。

## 面试题

- Q：Vue 的响应式原理是什么？ A：Vue 3 用 Proxy 代理对象、ref 收集依赖，数据变化时通知对应副作用重新执行。
- Q：组件通信有哪几种方式？ A：父子用 props / emit，跨层用 provide / inject，全局用 store，共享逻辑用 composable。
- Q：为什么推荐组合式 API？ A：逻辑按功能聚合在函数里，可抽成 composable 复用，比选项式按选项切片更好维护。
