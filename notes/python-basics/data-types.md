# Python 常用数据类型速查

## 一句话说清

`str` 不可变、`list` 可变、`tuple` 固定、`dict` 键值映射、`set` 去重无序。它们撑起了几乎所有业务逻辑：文本清洗用 str，批量处理用 list，配置与 JSON 用 dict，去重和交并差用 set。

## 要解决的问题

1. 五种类型各自适合什么场景？
2. 哪些操作会改原对象，哪些会返回新对象？
3. 为什么 `a = [1,2]; b = a` 之后改 `b` 会影响 `a`？
4. 新手最常踩的坑有哪些？

## 知识地图

- 字符串 `str`：不可变序列、格式化、高频方法
- 列表 `list`：增删改查、排序、遍历、推导式
- 元组 `tuple`：不可变、解包
- 字典 `dict`：安全访问、遍历、合并
- 集合 `set`：去重、交并差
- 可变对象的引用与拷贝陷阱

## 字符串 str

```python
s = "Python"
print(len(s), s[0], s[1:4], s[::-1])   # 6 P yth nohtyP
print(f"{name} {age:.2f}")             # f-string 格式化
```

高频方法：`strip/lstrip/rstrip`、`replace`、`split`、`join`、`lower/upper`、`startswith/endswith/isdigit/isalpha`。

```python
raw = "  a,b,c  "
parts = raw.strip().split(",")   # ['a', 'b', 'c']
print("-".join(parts))           # a-b-c
print("hello".replace("l", "L")) # heLLo
```

- 不可变：`s[0] = 'X'` 报错，`replace` 返回新字符串
- `"1" + 2` 报错，先 `int()` / `str()` 转换
- `split()` 默认按空白切；逗号分隔要 `split(",")`

## 列表 list

```python
a = [1, 2, 3]
a.append(4)        # 末尾追加
a.insert(1, 99)    # 插入到索引 1
a.extend([5, 6])   # 合并列表
a.remove(99)       # 删除第一个匹配值（不存在报错）
x = a.pop()        # 弹出末尾并返回
del a[0]           # 按索引删
a[0] = 100         # 修改
```

- `list.sort()` 就地排序返回 `None`；`sorted(list)` 返回新列表
- `reverse()` 就地反转
- 遍历：`for i, v in enumerate(nums)`；`sum/min/max` 直接可用
- 推导式：`[x * x for x in range(1, 6)]`

## 元组 tuple

```python
t1 = (1, 2, 3)
t2 = (4,)        # 单元素必须有逗号
t3 = 5, 6, 7     # 可以省略括号
a, b = (1, 2)
x, y = y, x      # 用解包交换两个变量
```

不可变，可作为 `dict` 的 key（内部元素也要可哈希）。`(4)` 是整数不是元组。

## 字典 dict

```python
user = {"name": "Tom", "age": 18}
print(user["name"])          # 键不存在会 KeyError
print(user.get("score", 0))  # 推荐：给默认值
user["score"] = 95
user.update({"city": "SZ"})
score = user.pop("score")    # 弹出并返回值
```

- 遍历键、值、键值对：`for k in user` / `.values()` / `.items()`
- 3.9+ 合并：`c = a | b`
- key 必须可哈希：`{[1,2]: "x"}` 会报错
- 常见场景：表单/配置、JSON 数据、计数统计

## 集合 set

```python
s = {1, 2, 2, 3}         # 自动去重 {1, 2, 3}
empty = set()            # {} 是空字典
s.add(4); s.remove(2); s.discard(99)

old = {"a", "b", "c"}; new = {"b", "c", "d"}
old & new    # 交集
old | new    # 并集
new - old    # 新增
```

无序，不能按索引取；不能放心打印顺序。

## 引用与拷贝

```python
a = [1, 2]
b = a
b.append(3)
print(a)        # [1, 2, 3] 同一个列表

a = [1, 2]
b = a.copy()
b.append(3)
print(a, b)     # [1, 2] [1, 2, 3] 浅拷贝

import copy
c = copy.deepcopy(a)   # 嵌套结构要深拷贝
```

## 常见误区

- 以为 `a = b` 是复制，其实是指同一个对象。
- 以为浅拷贝能隔断嵌套列表/字典的联动。
- 依赖 `set` 的打印顺序。
- 用 `[]` 访问可能不存在的键，而不是 `.get()`。

## 小结

记住两条线：**可不可变**（str/tuple 不可变，list/dict/set 可变）和**怎么安全访问**（`get`、`in`、浅/深拷贝）。这两条能避开大部分新手报错。

## 自测（带答案）

1. **list 和 tuple 的核心区别是什么？**
   list 可变、可增删改；tuple 不可变，可作为 dict 的 key（内部元素也要可哈希）。
2. **`a = b`、`a.copy()`、`copy.deepcopy(a)` 分别是什么效果？**
   赋值是同一个对象的引用；浅拷贝只复制第一层；深拷贝连嵌套对象一起复制。
3. **为什么推荐用 `dict.get(key, default)`？**
   键不存在时返回默认值，而不是抛出 KeyError。
4. **空集合怎么创建？**
   `set()`；`{}` 是空字典。
5. **`list.sort()` 的返回值是什么？**
   None（就地排序）；要新列表用 `sorted()`。

## 面试题

1. **为什么 dict 的 key 必须是可哈希的？**
   dict 基于哈希表实现，key 不可变才能保证哈希值稳定、定位一致。
2. **浅拷贝和深拷贝该怎么选？**
   结构只有一层用浅拷贝够；嵌套列表/字典要深拷贝，否则内层仍共享引用。
