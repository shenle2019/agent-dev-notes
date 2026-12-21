# 文件处理基础：读写改删与编码

## 一句话说清

文件操作的本质是"**打开 → 操作 → 关闭**"三步，资源必须释放；日常优先用 `pathlib`，写文件一定带上 `encoding="utf-8"`，模式 `w` 会瞬间清空原文件。

## 要解决的问题

1. 为什么需要学文件处理？
2. 文件操作的底层流程是什么？
3. `open` 的几种模式有什么区别，`w` 为什么危险？
4. `pathlib` 和 `open` 怎么选？
5. 读写改删怎么写才安全？

## 知识地图

- 为什么需要文件处理
- 底层三步骤：申请资源 → 数据交互 → 释放资源
- `open` 的模式与 `with` 写法
- `pathlib`：读取、写入、改写、删除
- 编码与换行符的坑

## 为什么需要文件处理

- **数据持久化**：内存易失，文件是永久载体
- **跨场景交互**：知识库、日志、报表都要读写文件
- **规避风险**：避免误删数据、资源泄露
- **提升效率**：封装成函数后不必重复编码

## 底层流程

| 手动 | 编程 |
| --- | --- |
| 打开 | 申请资源、拿到文件引用 |
| 编辑 | 在内存与磁盘之间读写数据 |
| 保存 | 刷新数据 |
| 关闭 | 释放资源 |

编程里对应三步：

1. **申请资源**：获取文件引用，建立连接通道
2. **数据交互**：磁盘 ↔ 内存的读写
3. **释放资源**：关闭引用，避免内存占用

## open：模式与 with

```python
open(文件路径, mode="r", encoding="utf-8")
```

| 模式 | 功能 | 注意 |
| --- | --- | --- |
| `r` | 只读（默认） | 文件不存在会 `FileNotFoundError` |
| `w` | 覆盖写 | 不存在则创建，存在则**清空原内容** |
| `a` | 追加写 | 不存在则创建，存在则在末尾追加 |
| `x` | 新建写 | 文件已存在报错 |
| `b` | 二进制 | 图片、音频等 |

```python
# 不推荐：中途报错会漏掉 close
f = open("data.txt", "r")
content = f.read()
f.close()

# 推荐：with 自动关闭
with open("data.txt", "r", encoding="utf-8") as f:
    content = f.read()

# 追加写日志
with open("log.txt", "a", encoding="utf-8") as f:
    f.write("line\n")
```

**`w` 模式会瞬间清空原文件，请慎用。**

## pathlib（官方推荐）

| 特性 | 原生 open | pathlib |
| --- | --- | --- |
| 路径处理 | 字符串拼接（易错） | Path 对象（安全拼接） |
| 资源关闭 | 手动 / with | 小文件自动关闭 |
| 代码简洁度 | 冗余 | 一行搞定 |

```python
from pathlib import Path

file_path = Path(__file__).parent / "data.txt"   # 基于当前脚本目录

# 读：小文件一次读完
content = file_path.read_text(encoding="utf-8")

# 读：大文件逐行（内存友好）
with file_path.open("r", encoding="utf-8") as f:
    for line in f:
        print(line, end="")

# 覆盖写
file_path.write_text("覆盖内容\n", encoding="utf-8")

# 追加写
with file_path.open("a", encoding="utf-8") as f:
    f.write("写入的内容\n")
```

### 改与删

改文件没有"原地改"这回事，流程是：**读 → 改 → 写**：

```python
def modify_file(file_path: str, old: str, new: str):
    file = Path(file_path)
    content = file.read_text(encoding="utf-8")
    file.write_text(content.replace(old, new), encoding="utf-8")
```

删文件用 `unlink()`，**没有回收站，谨慎使用**：

```python
def delete_file(file_path: str):
    file = Path(file_path)
    if file.exists():
        file.unlink()
```

## 常见误区

- `pathlib` 写文件**不会自动加换行**，要自己写 `\n`
- 忘了 `encoding="utf-8"`，Windows 下可能用 GBK 读 UTF-8 文件而乱码
- 以为 `write_text` 是追加，其实它默认覆盖
- 用字符串 `+` 拼路径，在 Windows 上很容易出错

## 小结

底层逻辑永远是"打开 → 操作 → 关闭，资源必释放"；先用 `pathlib`，写文件加换行符和编码；`w` 与 `unlink()` 是不可逆操作，动手前先 `exists()`。

## 自测（带答案）

1. **为什么 `w` 模式要慎用？**
   它会瞬间清空原文件内容，再写入新内容。
2. **为什么推荐 `with open(...)`？**
   代码块结束自动关闭文件，即使中途抛异常也会释放资源，避免资源泄露。
3. **pathlib 写文件最容易漏的一点是什么？**
   不会自动加换行符，需要自己写 `\n`。
4. **改文件内容的流程是什么？**
   读 → 改 → 写（覆盖）。没有真正的“原地修改”。
5. **`unlink()` 有什么风险？**
   删除文件不可逆，没有回收站，删前应先 `exists()` 确认。

## 面试题

1. **文件读写出现乱码通常是什么原因？**
   编码不一致：写入是 UTF-8 而读取按 GBK（或反过来），或没显式指定 encoding。
2. **大文件为什么不能直接 read()？**
   一次性读入内存，占用过高；应逐行迭代或分块读取。
