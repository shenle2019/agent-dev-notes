# Hermes Agent 实操手册（安装 · 配置 · 接消息平台）

## 一句话说清

Hermes 是一个**开源、带持久记忆、能自动学技能、可持续进化**的智能体框架：装好、配一个模型 API key、选好模型、接上消息平台，就能当数字同事用；后面还可以用 Python 做二次开发。

## 要解决的问题

1. 装之前要准备什么（环境、硬件、密钥）？
2. 怎么装、怎么配 key、怎么选模型？
3. 怎么部署到生产、怎么接飞书/钉钉/企业微信？
4. 常用命令与常见故障怎么处理？

## 核心定位与两种使用模式

**核心价值**：支持 200+ 主流 AI 模型一键切换、兼容 15+ 国内外消息平台（飞书、钉钉、企业微信等）、零安全漏洞记录、6 种部署方案，越用越贴合需求。

**两种模式**

- **零代码 / 轻代码**：命令行交互、技能商店一键安装、可视化配置；不需要写代码就能跑，适合快速上手和日常办公协作。
- **Python 二次开发**：作为标准 Python 库导入，通过 `AIAgent` 类调用，自定义智能体逻辑，集成到 Web 应用或自动化流水线。

> 本手册先讲零代码/轻代码；后续项目开发用 Python 二次开发。

## 一、前置准备

**环境**：Linux、macOS、WSL2（Windows 需先装 WSL2）、Android Termux。预装依赖只需 Git。

**硬件**：基础 1GB 内存 / 1 核 CPU / 500MB 磁盘；推荐 2–4GB 内存 / 2 核；本地跑大模型需要 16GB 以上显存。

**API 密钥（至少申请一个）**

| 提供商 | 适合场景 |
| --- | --- |
| 智谱 AI | 数学 / 编程 / 推理 |
| Kimi（月之暗面） | 长文本处理 |
| 豆包（火山方舟） | 通用、创意生成、办公协作 |
| DeepSeek | 代码生成、技术咨询、逻辑推理 |

国内用户优先选无需海外网络的平台。

## 二、部署与配置

### 1. 安装

**一键安装（推荐，自动配置 Python 3.11、Node.js v22、ripgrep、ffmpeg 等）**

```bash
curl -fsSL https://raw.githubusercontent.com/NousResearch/hermes-agent/main/scripts/install.sh | bash
source ~/.bashrc
hermes --version && hermes doctor
```

**手动安装（需要自定义配置时）**

```bash
git clone --recurse-submodules https://github.com/NousResearch/hermes-agent.git
cd hermes-agent
uv pip install -e ".[all]"
hermes --version
```

### 2. 配置 API 密钥

**方式一：命令行**

```bash
hermes config set ZHIPUAI_API_KEY 你的智谱API密钥
hermes config set OPENROUTER_API_KEY sk-or-v1-你的OpenRouter密钥
hermes config set KIMI_API_KEY 你的Kimi密钥
```

**方式二：编辑环境文件**

```bash
nano ~/.hermes/.env
```

写入 `ZHIPUAI_API_KEY=...`、`KIMI_API_KEY=...`、`OPENROUTER_API_KEY=...`、`OPENAI_API_KEY=...`，Ctrl+O 保存回车、Ctrl+X 退出。

### 3. 选模型

- 首次：`hermes model` 交互式选择提供商和模型。**底层模型需要 ≥64000 token 上下文**。
- 会话中切换（无需重启）：`/model claude-sonnet-4`、`/model openrouter:anthropic/claude`、`/model custom:qwen-2.5`。

### 4. 启动

```bash
hermes                              # 交互式终端
hermes chat -q "列出你能提供的运维相关帮助"   # 一次性查询
hermes setup                        # 全量配置向导（首次推荐）
```

### 5. 生产环境部署（Docker）

```bash
mkdir -p ~/.hermes
docker run -it --rm -v ~/.hermes:/opt/data nousresearch/hermes-agent setup   # 初始化配置

docker run -d --name hermes --restart unless-stopped \
  -v ~/.hermes:/opt/data nousresearch/hermes-agent gateway run              # 持久化运行

docker run -d --name hermes -v ~/.hermes:/opt/data \
  -e ZHIPUAI_API_KEY="你的密钥" nousresearch/hermes-agent gateway run        # 带密钥启动
```

用浏览器自动化需加 `--shm-size=1g`（分配共享内存）。

### 6. 接入消息平台（飞书 / 钉钉 / 企业微信）

```bash
hermes gateway setup     # 选择要接入的平台
hermes gateway           # 前台启动，调试看日志
hermes gateway install   # 后台常驻（Linux）
hermes gateway start
hermes gateway status
```

| 平台 | 关键配置项 | 要点 |
| --- | --- | --- |
| 飞书 | app_id、app_secret、verification_token | 开放平台创建企业自建应用，开通事件订阅与机器人 |
| 钉钉 | 应用凭据、DINGTALK_ALLOWED_USERS（白名单） | 创建企业应用，启用机器人 Webhook |
| 企业微信 | WECOM_BOT_ID、WECOM_SECRET | 后台创建机器人；**无需公网 IP**，支持 WebSocket 连接 |

## 三、常用命令速查

| 分类 | 命令 | 说明 |
| --- | --- | --- |
| 基础 | `hermes --version` | 查看版本 |
| 基础 | `hermes doctor --fix` | 环境诊断并尝试修复 |
| 基础 | `hermes chat -q "..."` | 一次性查询 |
| 配置 | `hermes config set 变量 值` | 设置 API 密钥等 |
| 配置 | `hermes config` / `config show` | 查看当前配置 |
| 配置 | `hermes config edit` | 编辑主配置 config.yaml |
| 配置 | `hermes config check` / `migrate` | 检查缺失 / 向导补全 |
| 模型 | `hermes model` | 交互式选模型 |
| 网关 | `hermes gateway setup/gateway/restart/status` | 配置/前台/重启/状态 |
| 排查 | `hermes logs -f` | 看实时日志 |
| 排查 | `hermes dump` | 导出调试信息 |
| 排查 | 会话内 `/compress` | 压缩上下文，解决长度超限 |
| 迁移 | `hermes claw migrate` | 从 OpenClaw 等框架迁移数据 |

## 四、实战场景示例

- **开发运维**：「检查以下 Python 代码中的漏洞，给出修复方案并说明原因」「每天上午 10 点检查 CI 流水线，失败时钉钉推送失败原因和排查建议」「生成备份 Linux 日志的 Shell 脚本，备份到 /data/backup，保留 30 天」。
- **办公协作**：「记录所有咨询问题和我的回复，相似问题自动引用历史对话精准回复」「提取会议要点，按待办/决策/焦点分类生成 Markdown 发群」「汇总群里上传的 Excel，去重按日期排序发我」。
- **数据分析**：「每周一 9 点采集销售数据，分析各品类环比增长，生成图表和 Markdown 报告发邮箱」「对比 1–4 月用户增长，找出增长最快的 3 个渠道并给建议」「CSV 转 JSON，保留字段，按用户 ID 升序」。
- **知识管理**：「把我发的文档笔记存入知识库，提问时自动引用并定期整理目录」「总结 Python 异步编程核心知识点+示例+常见问题」「把多篇文章核心观点按主题提炼成思维导图式总结」。

## 五、常见问题与解决

| 现象 | 原因 | 解决 |
| --- | --- | --- |
| `hermes` 提示 command not found | 环境变量未刷新或路径不在 PATH | `source ~/.bashrc`；把 `~/.local/bin` 加入 PATH |
| 配了 key 还是用不了模型 | key 错/过期，或模型与提供商不匹配 | `hermes config show` 核对；查余额；确认模型属于当前提供商 |
| 启动报 HTTP 400 | 模型名与提供商不匹配，或不支持 ≥64k token | `hermes model` 重选；选支持 ≥64000 token 的模型 |
| 飞书/钉钉收不到消息 | 配置错、白名单没设、网关没启动 | 核对 app_id 等；检查白名单；`hermes gateway restart` + `hermes logs -f` |
| Docker 后连不上 | Docker 守护进程没跑或无权限 | `docker info`；`sudo usermod -aG docker 用户名`；`docker ps` / `docker start hermes` |
| 本地模型卡顿或报错 | 显存不足或 Ollama 没起 | 确认显存 ≥16GB；重启 Ollama；换小模型（如 qwen-2.5-7B） |

## 六、使用注意

- **安全**：`.env` 存密钥，执行 `chmod 600 ~/.hermes/.env`。
- **成本**：云模型轻度约 $5–15/月，重度约 $50–100/月；本地模型零 API 费用，但看显存。
- **技能扩展**：可从 agentskills.io 下载现成技能包。
- **模型选择**：国内优先智谱、Kimi；海外模型可走 OpenRouter。
- **记忆管理**：重要信息自动写入 `MEMORY.md`（环境事实、经验教训）与 `USER.md`（用户偏好），可在 Hermes Workspace（Web 界面）查看。
- **版本更新**：定期执行 `hermes update` 获取新功能和安全补丁。

## 自测（带答案）

1. Hermes 要求底层模型上下文至少多大？→ 64000 token。
2. 一键安装后怎么验证？→ `hermes --version && hermes doctor`。
3. 接入消息平台的三步？→ `gateway setup` → `gateway`（或 install/start）→ `gateway status`。
4. 企业微信接入需要公网 IP 吗？→ 不需要，支持 WebSocket。
5. 密钥放哪、怎么保护？→ `~/.hermes/.env`，`chmod 600`。

## 面试题

- **Q：Hermes 的两种使用模式分别是什么？** 命令行/可视化零代码模式，和作为 Python 库的二次开发模式（`AIAgent` 类）。
- **Q：生产环境怎么部署 Hermes？** Docker 持久化运行网关，挂载 `~/.hermes` 数据目录，浏览器自动化加 `--shm-size=1g`。
- **Q：为什么配置了 key 还报模型错误？** 模型提供商与密钥不匹配，或模型不支持 64000 token 上下文。

## 延伸与关联

- [Hermes 与 LangChain/LangGraph](hermes-vs-langchain.md)：Hermes 的定位与三者关系。
- [Hermes vs OpenClaw](hermes-vs-openclaw.md)：两种生态路线对比。
- [技术选型与项目架构](tech-stack.md)：后续用 Hermes 做项目工程治理层。
- 提前提示：Windows 需要 WSL2，本机环境差异要在动手前确认。
