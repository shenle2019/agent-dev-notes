# Vite 工程初始化：目录、规范、配置

## 一句话说清

Vite 工程初始化要定三件事：**目录按功能分、规范统一约定、配置管好三样（路径别名、环境变量、跨域代理）**。初始化对了，后面写页面只在 `views` / `components` 里加文件，不用改配置。

## 要解决的问题

1. 一个 Vue 项目该建成什么目录结构？
2. 编码规范要在哪些地方约定？
3. 路径别名、环境变量、跨域代理怎么配？
4. 为什么用 Vite 而不是 Webpack？AI 能不能帮忙初始化？

## 知识地图

- Vite 是什么、为什么快
- 项目创建与目录结构
- 编码规范约定
- 配置三件套：alias / env / proxy
- 用 AI 初始化的提示词写法

## Vite 是什么

- 基于原生 ESM 的开发服务器，**冷启动快**、热更新快
- 生产打包用 Rollup（当前集成在 Vite 内部）
- 开发环境下依赖预构建（esbuild），改代码只重新编译改动模块

## 创建项目

```bash
npm create vite@latest my-app -- --template vue
cd my-app
npm install
npm run dev      # 开发
npm run build    # 生产构建
npm run preview  # 预览构建产物
```

## 目录结构（按功能分）

```text
src/
├── api/            # 接口请求
├── assets/         # 静态资源
├── components/     # 公共与业务组件
│   ├── layout/
│   ├── chat/
│   └── history/
├── router/         # 路由
├── stores/         # 状态
├── utils/          # 工具函数
├── views/          # 页面
├── App.vue
└── main.js
```

- 按**功能域**分目录，不要按文件类型堆一个 `components` 里几千个文件
- 每个目录只放同类职责的文件，新建功能时知道放哪

## 编码规范约定

- 组件名大驼峰（`MessageBubble.vue`），引用处一致
- 变量、方法小驼峰，常量全大写
- 统一格式化工具与 ESLint 配置，提交前跑一次
- 接口统一走 `api/`，不要在组件里散落 `fetch`
- 复用逻辑抽 `composables/`，不在页面里复制粘贴

## 配置三件套

**路径别名 `@`**

```js
// vite.config.js
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import path from 'node:path'

export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: { '@': path.resolve(__dirname, 'src') },
  },
})
```

**环境变量**

```text
.env                # 所有环境
.env.development    # 开发
.env.production     # 生产
```

- 变量名必须 `VITE_` 开头才能在客户端读到
- 用 `import.meta.env.VITE_API_BASE` 访问
- 密钥类不要写进 `VITE_` 变量（会打到前端包里）

**跨域代理**

```js
server: {
  proxy: {
    '/api': {
      target: 'http://localhost:8000',
      changeOrigin: true,
    },
  },
}
```

- 开发环境用代理绕开跨域，代码里请求 `/api/...`
- 生产环境由后端 / 网关处理跨域，前端用统一的 `baseURL`

## 用 AI 初始化

给 AI 的提示词要写清：技术栈（Vue3 + Vite）、目录结构要求、规范（组件命名、路径别名）、要配的三件事（alias / env / proxy）。AI 生成后**逐项核对配置是否生效**，不能只看文件存在。

## 常见误区

- 所有组件塞进一个 `components/` 平铺目录，文件一多找不到。
- 环境变量没加 `VITE_` 前缀，读到 `undefined`。
- 把秘钥写进 `VITE_` 变量，暴露在前端代码里。
- 配了代理但请求 URL 写死 `http://localhost:8000`，代理根本没走。

## 自测（带答案）

1. **Vite 为什么开发启动快？** 基于原生 ESM 按需编译，依赖用 esbuild 预构建；Webpack 要先把整个依赖图打包。
2. **`VITE_` 前缀的作用？** 标记哪些变量可以被前端代码读取，防止把服务端变量泄露到浏览器。
3. **路径别名解决了什么？** 用 `@/components/x` 替代 `../../components/x`，重构目录时不用改一堆相对路径。

## 面试题

- Q：Vite 和 Webpack 的核心差别？ A：Vite 开发态用原生 ESM 按需编译、依赖预构建，Webpack 用打包器先构建完整模块图；生产上 Vite 用 Rollup。
- Q：前端如何解决开发环境跨域？ A：devServer 配 proxy 把请求转发到后端，或后端配 CORS。
- Q：环境变量怎么管理？ A：按环境分文件，`VITE_` 前缀暴露给客户端，敏感信息放后端。
