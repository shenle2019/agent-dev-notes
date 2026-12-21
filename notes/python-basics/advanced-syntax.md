# Python 进阶语法：注解、推导式、装饰器、OOP 与 Pydantic

## 一句话说清

五个特性各解决一个痛点：**类型注解**让代码易读、**推导式**让代码简洁、**装饰器**让逻辑复用、**面向对象**让结构清晰、**Pydantic** 让参数安全。学习顺序是：可读 → 简洁 → 可复用 → 参数安全。

## 要解决的问题

1. 类型注解是强制的吗？有什么实际价值？
2. 装饰器为什么"不修改原函数就能加功能"？
3. 类、实例、`self` 到底怎么理解？
4. 手动 `if/else` 校验参数太累，怎么用 Pydantic 替代？

## 知识地图

- 类型注解：变量与函数注解、易错点
- 推导式：列表/字典/集合
- 装饰器：核心结构、`*args/**kwargs`、`@` 语法糖
- 面向对象：类与实例、`__init__`、实例方法
- Pydantic：`BaseModel` + `Field` 做强制校验

## 类型注解

```python
name: str = "张三"
scores: list[int] = [90, 85, 95]
user_info: dict[str, int] = {"id": 1, "age": 18}
phone: str | None = None

def add(a: int, b: int = 0) -> int:
    """两数相加"""
    return a + b
```

- **只是提示，不强制**：Python 运行时不会因为你标了 `int` 就拒绝字符串
- 容器要标内部类型：`list[int]` 而不是只写 `list`
- 价值：可读性、编辑器补全与报错提示，也是 Pydantic 的基础

## 推导式

```python
# 普通循环
nums = []
for x in range(10):
    if x % 2 == 0:
        nums.append(x * 2)

# 推导式
nums = [x * 2 for x in range(10) if x % 2 == 0]   # [0,4,8,12,16]
```

语法：`[表达式 for 变量 in 可迭代对象 if 条件]`；把 `[]` 换成 `{}` 就是字典/集合推导式。逻辑简单时用，复杂时还是普通循环可读性更好。

## 装饰器

作用：**不修改原函数代码**，动态给函数添加功能（日志、计时、权限控制）。

```python
def logger(func):
    def wrapper(*args, **kwargs):
        print(f"【日志】{func.__name__} 开始执行")
        result = func(*args, **kwargs)   # 调用原函数并接收返回值
        print(f"【日志】{func.__name__} 执行结束")
        return result
    return wrapper

@logger
def say_hello(name):
    print(f"你好，{name}")
```

- 结构：装饰器函数 → 内部 `wrapper` → 返回 `wrapper`
- `@logger` 等价于 `say_hello = logger(say_hello)`
- `wrapper` 必须接收 `*args, **kwargs` 并 `return` 原函数的结果，否则接口就变了

## 面向对象

- **类**是设计图纸，**实例**是用图纸造出来的具体对象，`self` 指实例本身
- 把数据（属性）和逻辑（方法）打包在类里，便于管理和维护
- `__init__` 负责属性初始化

```python
class Student:
    def __init__(self, name: str, age: int, score: float = 60):
        self.name = name
        self.age = age
        self.score = score

    def say_hi(self):
        print(f"我是{self.name}，成绩{self.score}分")

    def update_score(self, new_score):
        if 0 <= new_score <= 100:
            self.score = new_score
```

## Pydantic 参数校验

基于类型注解的**强制**校验工具，替代手写 `if/else`。

```python
# pip install pydantic
from pydantic import BaseModel, Field, ValidationError

class Student(BaseModel):
    name: str = Field(min_length=2, max_length=10)
    age: int = Field(ge=18, le=30)
    score: float = Field(default=60, gt=0, lt=100)

try:
    valid_data = Student(**params)   # 自动校验 + 类型转换
except ValidationError as e:
    print(e)
```

常用规则：`min_length/max_length`、`ge/le/gt/lt`、`default`、`email`。适用场景：API 接口参数、用户输入、外部数据接入。

## 五者对比

| 知识点 | 核心作用 | 典型场景 |
| --- | --- | --- |
| 类型注解 | 变量贴类型标签，提升可读性 | 团队协作、大型项目 |
| 推导式 | 精简循环，简化代码 | 数据筛选、列表生成 |
| 装饰器 | 复用逻辑，动态扩展 | 日志、计时、权限控制 |
| 面向对象 | 封装数据和逻辑 | 复杂对象管理（用户/商品） |
| Pydantic | 强制校验，保障安全 | 接口参数、用户输入校验 |

## 常见误区

- 以为写了类型注解就等于做了校验（不会，必须靠 Pydantic 或手动校验）。
- 装饰器忘了 `return` 原函数结果，被装饰的函数就"没返回值"了。
- 一个类塞进几十个方法，职责不清。
- 用推导式写嵌套多层逻辑，结果没人看得懂。

## 小结

注解管可读，推导式管简洁，装饰器管复用，OOP 管结构，Pydantic 管安全。五件套是写可维护脚本的最小工具箱。

## 自测（带答案）

1. **类型注解是强制的吗？**
   不是，只是提示，运行时不会强制校验；强制校验要靠 Pydantic 或手动检查。
2. **装饰器 `@logger` 等价于什么？**
   `say_hello = logger(say_hello)`。
3. **OOP 里的 `self` 是什么？**
   指向实例本身。
4. **Pydantic 替代了什么？**
   替代手写的 if/else 参数校验，基于类型注解自动校验并转换类型。
5. **推导式什么时候不该用？**
   逻辑复杂、可读性变差时，还是用普通循环更清楚。

## 面试题

1. **装饰器如何保留原函数的元信息？**
   用 `functools.wraps(func)` 装饰 wrapper，保留 __name__、__doc__ 等。
2. **Pydantic 校验的流程大致是什么？**
   读取类型注解与 Field 规则，解析输入、做类型转换与约束校验，失败抛 ValidationError。
