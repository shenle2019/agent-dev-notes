# Python 依赖与环境管理

## 一句话说清

每个项目一个虚拟环境，用 `pip` 装依赖，用 `requirements.txt` 锁版本。**很多"代码跑不通"的问题不在代码，而在环境不一致**——隔离、记录、复现三步做齐，你的脚本在任何机器上都能跑。

## 要解决的问题

1. 为什么同一个脚本在别人电脑上就跑不起来？
2. `python -m venv .venv` 到底做了什么，怎么激活、怎么退出？
3. `pip` 的五个必会命令是什么？
4. 怎么把依赖固定下来，让别人一键复现？

## 知识地图

- 不管理环境会遇到的四类问题
- 三个核心概念：依赖、虚拟环境、版本锁定
- `venv` 创建 / 激活 / 退出
- `pip` 常用命令
- 标准流程模板

## 为什么必须管理环境

- **版本冲突**：多个项目升级同一个库，互相打架
- **库更新报错**：代码没动，库升级后行为变了
- **别人跑不起来**：环境不同，复现失败
- **结论**：很多问题不在代码，而在运行环境不一致

## 三个核心概念

| 概念 | 是什么 | 解决什么问题 |
| --- | --- | --- |
| 项目依赖 | 调用别人写好的工具包 | 不重复造轮子 |
| 虚拟环境 | 每个项目独立的运行空间 | 防止依赖互相污染 |
| 版本锁定 | 记录当前所用库及版本 | 跨设备一致复现 |

## venv 实操

```bash
# 创建（在项目根目录）
python -m venv .venv

# 激活（macOS / Linux）
source .venv/bin/activate

# 激活（Windows PowerShell）
.\.venv\Scripts\Activate.ps1

# 退出
deactivate
```

激活后终端提示符前会出现 `(.venv)`，说明当前用的 Python 和 `pip` 都来自这个环境。

## pip 必会五个命令

```bash
pip install requests            # 安装
pip list                        # 查看已安装
pip uninstall requests          # 卸载
pip freeze > requirements.txt   # 导出依赖文件
pip install -r requirements.txt # 按文件装回
```

## 标准流程模板

```bash
python -m venv .venv
# 激活环境...
python -m pip install -r requirements.txt
```

- **隔离**：一个项目一个 `.venv`
- **记录**：`requirements.txt` 写清依赖和版本
- **复现**：一条 `pip install -r requirements.txt` 装回
- 用 `python -m pip install` 而不是直接 `pip install`，保证用的是当前环境的 pip

## 常见误区

- 在系统全局装包，项目之间互相污染。
- 忘了把 `.venv/` 加进 `.gitignore`，把整个环境提交进仓库。
- 只写了 `requirements.txt` 但没锁版本（`requests` vs `requests==2.31.0`），下次装到的可能是新版本。

## 小结

先隔离（venv），再记录（requirements.txt），最后能一键复现——"环境问题"就不会再变成玄学。

## 自测（带答案）

1. **为什么每个项目要一个虚拟环境？**
   隔离依赖，避免不同项目的库版本互相冲突污染。
2. **为什么推荐 `python -m pip install` 而不是直接 `pip install`？**
   前者明确用当前 Python 解释器对应的 pip，避免装到别的环境里。
3. **`pip freeze > requirements.txt` 做了什么？**
   把当前环境已安装的包及版本导出到文件，方便别人一键复现。
4. **依赖版本锁定的意义是什么？**
   保证跨设备、跨时间的安装结果一致，避免库升级导致的行为变化。

## 面试题

1. **遇到依赖版本冲突怎么排查？**
   先确认当前用的是哪个解释器/环境的 pip；用 venv 隔离项目；把依赖锁定在 requirements.txt 并复现安装。
2. **虚拟环境的实现原理是什么？**
   独立的目录结构（包含 bin/Scripts 与 site-packages），切换 sys.prefix 与 sys.path，让 Python 从该环境查找解释器与包。
