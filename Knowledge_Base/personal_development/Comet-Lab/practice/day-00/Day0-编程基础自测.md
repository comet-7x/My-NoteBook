---
title: Day 0 编程基础自测
date: 2026-12-24
tags: [Dev, Python, Comet-Lab]
aliases: [Day 0 六个知识领域自测]
---

# Day 0 · 编程基础自测

六题相互独立，使用 Python 3.13，无需查看项目源码。先凭记忆作答，拿不准就标个 `?` 继续。前四题写完后可以运行核对。

## 1　Python 数据结构

```python
a = {"id": 7, "name": "Ada"}
b = {"id": 8, "name": "Bo"}
```

每行都从新的 `out = []` 开始。写出执行后的列表，可以用 `a`、`b` 代替完整字典，保留所有中括号。

| 单独执行的操作              | 执行后的 out                                                |
| -------------------- | ------------------------------------------------------- |
| `out.append([a, b])` | `[[{"id": 7, "name": "Ada"}, {"id": 8, "name": "Bo"}]]` |
| `out.extend([a, b])` | `[{"id": 7, "name": "Ada"}, {"id": 8, "name": "Bo"}]`   |
| `out.extend(a)`      | `[{"id": 7, "name": "Ada"}]`                            |

用一句话说明后两行分别迭代了什么，每次取到什么。
>`out.extend([a, b])`的含义是先逐个取出列表`[a, b]`里面的元素，然后逐个`append`，代码可以理解为：
>
>```python
>for item in [a,b]:
>	out.append(item)
>```
>`out.extend(a)`同理，只不过元素长度从2变为1



## 2　Python 类型系统

```python
from dataclasses import dataclass
from enum import StrEnum

class Role(StrEnum):
    USER = "user"

@dataclass
class Message:
    role: Role
    content: str
```

先按原代码判断，忽略静态检查器。构造成功就写两个字段的实际类型名，失败就写异常类名。

| 独立调用                          | role 的类型               | content 的类型      | 异常（若有）                                                                                                             |
| ----------------------------- | ---------------------- | ---------------- | ------------------------------------------------------------------------------------------------------------------ |
| `Message(Role.USER, "Hi")`    | 预期：Role<br>实际：<br>Role | 预期：str<br>实际：str | 预期：无                                                                                                               |
| `Message(Role.USER.value, 7)` | 预期：Role<br>实际：<br>Role | 预期：报错<br>实际：int  | 预期报错：<br>1. Role.USER.value值为str，但是因为符合Role的值，我猜测会自动转换为Role<br>2. 因为content的类型为int而不是str；<br>实际：没有报错，conetnt内容为整数7 |
| `Message("guest", "Hi")`      | 预期：报错<br>实际：<br>str    | 预期：str<br>实际：str | 预期报错：guest不是Role类型<br>实际：role为字符串"guest"，content为字符串"Hi"                                                           |

现在只改 `Message` 的类体。让 `"user"` 和 `Role.USER` 都存成枚举成员，让 `"guest"` 在构造时抛出 `ValueError`。正文不用校验。**只写需要新增的代码。**

## 3　Python 对象模型

```python
from copy import deepcopy

a = [{"n": 1}]
b = a
c = a.copy()
d = deepcopy(a)
print(a is b, a is c, a[0] is c[0], a == d, a[0] is d[0])

c[0]["n"] = 2
b.clear()
print(a, b, c, d)
```

写出两行输出。结合浅拷贝和深拷贝，说明赋值 `c[0]["n"] = 2` 和 `b.clear()` 各改动了哪个对象。
>`print(a is b, a is c, a[0] is c[0], a == d, a[0] is d[0])`预期输出：True，False，Ture，Ture，False
>原因：
>1. 在python中，赋值操作只有整数，浮点数，字符串等单一变量是真正的重新赋值，会更新地址，字典，对象都是创建一个新的引用
> 2. 浅拷贝，两个数组确实地址不一样了，但是因为里面是字典，浅拷贝无法更新地址
> 3. 同上
> 4. 深拷贝，会递归负责所有内容，所以产生的对象是新的
> 5. 同上
> 实际输出：True False True True False
> `c[0]["n"] = 2`，实际修改了c和a，`b.clear()`实际修改a和b，按照我的理解，预期输出：
> `[] [] [] [{'n': 1}]`
> 实际输出：`[] [] [{'n': 2}] [{'n': 1}]`，不清楚为什么


## 4　边界条件

```python
def recent(xs, count):
    return xs[-count:]
```

1. 调用 `recent(["A", "B", "C"], 0)` 会返回什么？解释切片起点是怎么算出来的。
2. 重写这个函数。输入 `xs` 是列表，`count` 是整数。按原顺序返回末尾 `count` 项，结果是新列表，原列表不变。可以取零项或全部，空列表也要支持。数量为负或超过列表长度时抛 `ValueError`。
3. 若改成用整数 `index` 读取单个元素，下标从 0 开始，禁止负下标。写出 `index` 和 `count` 各自的合法范围，用 `len(xs)` 表示上界。
---
1. 调用 `recent(["A", "B", "C"], 0)` 会返回`["A", "B", "C"]`，0等于-0，就是`[0:]`，那么就是从第一个元素取到最后一个
2. 重写答案：
```python
def recent(xs: list, count: int):
    if count < 0 or count > len(xs):
        raise ValueError("count out of range")

    return xs[-count:] if count > 0 else []
```
3. index:`[0, len(xs)-1]`

## 5　软件设计

聊天程序保存完整历史，发给模型时只取最近 10 条，不足时全取。当前业务代码直接创建 `MemoryStore()`。消息可变，调用方修改写入时的原对象或查询返回的对象，都不能改变已存历史。

用几句话说明你的方案。可以用函数或类，无需写完整实现。

- **职责与依赖**　谁保存历史，谁选择消息，业务代码依赖什么，谁选定具体存储？结合“修改发送条数”和“换成数据库”两次独立变化，说明如何体现单一职责原则（SRP）和依赖倒置原则（DIP）。
- **数据所有权**　写入和查询时，你分别怎样防止外部改动影响历史？
- **返回值**　`clear_messages(session_id)` 清空历史并保留会话。空会话也能清空，会话不存在时抛 `KeyError`。界面只能用这一次调用的返回值显示清掉了多少条。你选什么返回类型？空会话返回什么？为什么？
1. 我理解`MemoryStore()`和`MessageManager`是两个分开的组件，他两可能被`AgentContext`类管理，例如以下代码:
```python
class MessageManager:
	pass

class BaseMemoryStore:
	def __init__():
		pass
	def get()
		pass
	def update()
		pass

class LocalMemoryStore(BaseMemoryStore):
	def __init__():
		pass
	def get()
		pass
	def update()
		pass

calss AgentContext
	def __init__(message_manager, memory_store: BaseMemoryStore):
		self.message_manager = message_manager
		self.memory_store = message_manager
```
2. 写入和查询时，需要做到返回的数据被深拷贝，和原对象不共用一个引用
3. 界面只能用这一次调用的返回值显示清掉了多少条。选int返回类型？空会话返回0或者报错，前提是当前会话有没有被创建

## 6　测试与调试

**你负责给别人写的删除函数设计测试。** 假设 `remove_at(xs, index)` 已导入。无需找源码、实现函数或运行测试。

函数按从 0 开始的整数下标删除一项。成功时，它返回被删的值，同时修改原列表，剩余元素顺序不变。下标为负或超出末尾时，它抛出 `IndexError`，原列表不变。

例如，若 `xs = ["红", "黄", "蓝"]`，调用 `remove_at(xs, 1)` 后，返回值是 `"黄"`，此时 `xs` 是 `["红", "蓝"]`。测试时要分别检查这两件事。

### 第一步　给正确的函数设计四个边界测试

每行都从全新的 `xs = ["A", "B", "C"]` 开始。先填第一行，再填其余三行。

| 要试的位置      | 传入的 index | 应返回的值或抛出的异常  | 调用后的 xs      |
| ---------- | --------- | ------------ | ------------ |
| 第一个合法下标    | 0         | A            | `["B", "C"]` |
| 最后一个合法下标   | len(xs)-1 | C            | `["A", "B"]` |
| 比最小合法下标小 1 | -1        | out of range | -            |
| 比最大合法下标大 1 | len(xs)-2 | B            | `["A", "C"]` |

旧版本有个错误，删除最后一项时会误抛 `IndexError`。为了防止它复发，把表中能发现这个错误的那一行写成 Python 测试。调用一次函数，用 `assert` 分别检查返回值和原列表。这个用例叫**回归测试**，算在上面四个里。

### 第二步　故意把函数改坏，看看你的测试能否发现

这叫**变异测试**。想象有两个版本，各自只有下面这一个错误。你只需在纸上推演。

- **甲**　成功删除后，列表变化正确，函数总是返回 `None`。
- **乙**　先读出指定下标的值，再从头找，删掉第一个等于这个值的元素。返回值正确。

甲：

| 要试的位置      | 传入的 index | 应返回的值或抛出的异常  | 调用后的 xs      |
| ---------- | --------- | ------------ | ------------ |
| 第一个合法下标    | 0         | None         | `["B", "C"]` |
| 最后一个合法下标   | len(xs)-1 | None         | `["A", "B"]` |
| 比最小合法下标小 1 | -1        | out of range | -            |
| 比最大合法下标大 1 | len(xs)-2 | None         | `["A", "C"]` |
错误的位置，没有return返回

乙：

| 要试的位置      | 传入的 index | 应返回的值或抛出的异常  | 调用后的 xs      |
| ---------- | --------- | ------------ | ------------ |
| 第一个合法下标    | 0         | A            | `["B", "C"]` |
| 最后一个合法下标   | len(xs)-1 | C            | `["A", "B"]` |
| 比最小合法下标小 1 | -1        | out of range | -            |
| 比最大合法下标大 1 | len(xs)-2 | B            | `["A", "C"]` |
错误的位置：需要记录位置和值，删除指定位置的值而不是第一个
错误的情况:`xs = ["A", "B", "A", "C"]`
`assert xs == ["A", "B", "C"] 

分别用第一步的四行去检查甲、乙。每个版本写一句判断即可。

- 如果能发现错误，指出哪一行的哪项检查会失败。
- 如果四行全都通过，换一组列表和下标，让错误暴露出来。写出正确结果和错误版本实际会给出的结果。

---

## 相关笔记

- [[Python_dataclass详解|Python dataclass]]
