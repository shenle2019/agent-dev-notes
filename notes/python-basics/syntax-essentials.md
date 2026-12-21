# Python 语法必需项速查

## 一句话说清

Python 的代码块靠**缩进**界定，语句靠**冒号**开启；它能用最少的符号把"变量、判断、循环、函数、模块、文件、异常"写清楚——这些是读懂任何 Python 脚本的最低要求。

## 要解决的问题

1. 为什么 Python 对缩进这么严格，报 `IndentationError` 怎么查？
2. 写模块、包时，导入为什么总是失败？
3. 控制流、推导式、异常处理的惯用写法是什么？
4. 哪些报错一看到就知道往哪查？

## 知识地图

- 语法骨架：缩进、注释、变量命名、类型与运算符
- 控制流：`if/elif/else`、`match/case`、`for/while`、`break/continue/pass`
- 推导式：一行生成列表/字典/集合
- 函数、模块、包：`import`、`if __name__ == "__main__"`、`python -m`
- 基础 I/O 与异常：`open`、`try/except/else/finally`、`raise`
- 报错速查表

## 缩进与注释

```python
# 每层缩进 4 个空格，不要混用 Tab
x = 5
if x > 0:
    print("正数")
    print("仍在 if 块中")
print("离开 if 块")  # 回到父级缩进
```

- 冒号 `:` 表示"下面开始一个代码块"，下一行必须缩进
- `IndentationError: expected an indented block`：冒号后缺少缩进
- `IndentationError: unindent does not match any outer indentation level`：同层级缩进不一致，多半是 Tab/空格混用
- 函数/类/模块开头用 `"""..."""` 写文档字符串，`help()` 能读出来

## 命名与类型

- 命名规则：字母、数字、下划线，不能以数字开头；大小写敏感；不能与关键字同名
- 推荐 `snake_case`
- 基础类型：`int` `float` `str` `bool` `None`
- 查看类型：`type(x)`、`isinstance(x, str)`
- `input()` 返回的永远是 `str`，要数字就得 `int(input(...))`
- 假值：`0`、`0.0`、`""`、`[]`、`{}`、`set()`、`None`；其他多数为真
- 运算符：`/` 永远得浮点，`//` 整除，`%` 取模，`**` 幂；`80 <= score < 90` 可链式比较；`and/or/not` 短路；`is` 判断同一个对象（常用于 `is None`）

## 控制流与推导式

```python
if score >= 90:
    grade = "优秀"
elif score >= 80:
    grade = "良好"
else:
    grade = "及格"
```

`match/case`（3.10+）适合命令分发和结构匹配：

```python
match cmd:
    case "start":
        print("启动")
    case _:
        print("未知命令")
```

- `for i in range(1, 5)` 左闭右开，得到 1、2、3、4
- 遍历字典：`for k in user` 是键；`for k, v in user.items()` 最常用
- `while` 必须更新条件避免死循环
- `break` 结束整个循环，`continue` 跳过本轮，`pass` 占位

```python
squares = [i * i for i in range(1, 6)]          # [1,4,9,16,25]
evens = [i for i in range(1, 11) if i % 2 == 0]
square_map = {i: i * i for i in range(1, 4)}    # {1:1, 2:4, 3:9}
even_set = {i for i in range(10) if i % 2 == 0}
```

## 函数、模块与包

```python
def add(a, b):
    """返回 a+b"""
    return a + b

def f(a, b=0, *args, **kwargs):
    print(a, b, args, kwargs)
```

参数顺序：位置参数 → 默认参数 → `*args` → `**kwargs`。**默认参数不要用可变对象**：

```python
def append_item(x, arr=None):
    if arr is None:
        arr = []
    arr.append(x)
    return arr
```

- 一个 `.py` 文件就是一个模块：`import math as m`、`from math import sqrt, pi`
- `if __name__ == "__main__":` 让代码被 `import` 时不自动执行
- 包是带 `__init__.py` 的目录；包内用相对导入 `from .utils import helper`
- **从项目根目录 `python -m mypkg.calc` 运行**，不要 `python mypkg/calc.py`，否则相对导入会失败

## 文件读写与异常

```python
with open("test.txt", "w", encoding="utf-8") as f:
    f.write("第一行\n")

with open("test.txt", "r", encoding="utf-8") as f:
    content = f.read()
```

模式：`r` 只读（不存在报错）、`w` 覆盖、`a` 追加、`x` 新建（已存在报错）、`b` 二进制。文件操作一律 `with` + `encoding="utf-8"`。

```python
try:
    x = int("12x")
except ValueError as e:
    print("转换失败：", e)
else:
    print("没有异常才会执行")
finally:
    print("无论如何都会执行")
```

`raise ValueError("amount 不能为负数")` 可以主动抛出更明确的错误。优先捕获具体异常，不要随手 `except Exception`。

## 报错速查

| 报错 | 常见原因 | 怎么查 |
| --- | --- | --- |
| `IndentationError` | 缩进不一致、冒号后缺缩进、Tab/空格混用 | 统一 4 空格，打开空白字符显示 |
| `ModuleNotFoundError` | 运行目录不对、包结构不对、模块名拼错、和标准库重名 | 在项目根运行，别把文件命名成 `math.py`，必要时 `python -m` |
| `ValueError` | `int("abc")` 这类转换失败 | 输入校验，`try/except` |
| `IndexError` / `KeyError` | 越界、键不存在 | `len()` 检查，`dict.get(key, default)` |
| `TypeError` | `"1" + 2`、把 `None` 当数字用 | 先转换类型，检查 `is None` |

## 常见误区

- 把缩进当成"排版风格"——它是语法。
- 在包里直接跑文件，然后抱怨相对导入报错。
- 用 `except Exception: pass` 吞掉错误，结果 bug 更难查。

## 小结

把缩进、控制流、函数、模块、文件、异常这六件事写顺，就能读懂绝大多数 Python 脚本；报错表留着，出问题时先查它。

## 自测（带答案）

1. **为什么 Python 的缩进是语法而不是排版？**
   Python 用缩进界定代码块，冒号表示“下面开始一个代码块”，缩进不一致会直接抛 IndentationError。
2. **`python -m mypkg.calc` 和 `python mypkg/calc.py` 有什么区别？**
   前者从包的角度运行，模块有包上下文，相对导入能正常工作；后者把文件当脚本直接跑，包内相对导入会失败。
3. **`try/except/else/finally` 的执行顺序是什么？**
   try 正常执行则走 else，有异常走 except，最后无论是否有异常都执行 finally。
4. **`w` 模式和 `a` 模式的区别？**
   w 会清空原文件再写（文件不存在则创建）；a 在文件末尾追加（不存在则创建）。

## 面试题

1. **`if __name__ == '__main__'` 的作用是什么？**
   让入口代码只在文件被直接运行时执行，被 import 时不自动跑。
2. **`is` 和 `==` 的区别？**
   == 比较值是否相等；is 比较是否是同一个对象，常用于判断 None。
3. **为什么默认参数不要用可变对象？**
   默认参数在函数定义时只求值一次，可变对象会被多次调用共享并累积修改。
