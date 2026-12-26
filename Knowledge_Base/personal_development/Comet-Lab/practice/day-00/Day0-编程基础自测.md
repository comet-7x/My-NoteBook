---
title: Day 0 编程基础自测
date: 2026-12-24
tags: [Dev, Python, Comet-Lab]
aliases: [Day 0 六个知识领域自测]
---

# Day 0 · 编程基础自测

> [!tip] 直接复习请看 [[Day0-编程基础速查|六题参考答案与速查]]
> 这里保留一份自测。六题互相独立，使用 Python 3.13。重做时先自己判断，再展开各题的订正。[[#本轮复盘|首轮记录]]区分了个人作答、提示后完成和教练补充。

## 1　Python 数据结构

```python
a = {"id": 7, "name": "Ada"}
b = {"id": 8, "name": "Bo"}
```

每行都从新的 `out = []` 开始。写出执行后的列表，可以用 `a`、`b` 代替完整字典，保留所有中括号。

1. `out.append([a, b])`
2. `out.extend([a, b])`
3. `out.extend(a)`

用一句话说明后两行分别迭代了什么，每次取到什么。

> [!success]- 核对 · 容器的层数和元素类型
> | 操作 | 执行后的 out |
> | --- | --- |
> | `out.append([a, b])` | `[[a, b]]` |
> | `out.extend([a, b])` | `[a, b]` |
> | `out.extend(a)` | `["id", "name"]` |
>
> 第一行把整个列表作为一个元素加入。第二行迭代列表，每次取出一个字典。第三行直接迭代字典，按插入顺序取出两个键。第二、三行都添加了两个元素，元素类型不同。
>
> 第二行在这里相当于逐个追加。
> ```python
> for item in [a, b]:
>     out.append(item)
> ```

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

1. `Message(Role.USER, "Hi")`
2. `Message(Role.USER.value, 7)`
3. `Message("guest", "Hi")`

接着只改 `Message` 的类体。让 `"user"` 和 `Role.USER` 都存成枚举成员，让 `"guest"` 在构造时抛出 `ValueError`。正文不用校验。只写需要新增的代码。

> [!success]- 核对 · 原定义的运行结果
> | 调用 | role 的实际类型 | content 的实际类型 | 异常 |
> | --- | --- | --- | --- |
> | `Message(Role.USER, "Hi")` | `Role` | `str` | 无 |
> | `Message(Role.USER.value, 7)` | `str` | `int` | 无 |
> | `Message("guest", "Hi")` | `str` | `str` | 无 |
>
> 原类没有显式校验。`Role.USER.value` 是字符串，值与枚举成员相等也不会自动转换。`content: str` 也不会在运行时拒绝整数。检查字段的具体类型可用 `type(message.role)`。

> [!example]- 教练补充 · 构造时校验
> 在 `Message` 类体中新增下面的方法。此时 `Role(...)` 负责转换和校验，非法值会引发 `ValueError`。
> ```python
> def __post_init__(self) -> None:
>     self.role = Role(self.role)
> ```
> [消息管理器](message_manager.py)中的 `SingleMessage` 也在 `__post_init__` 中处理角色。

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

> [!success]- 核对 · 哪个对象发生了变化
> ```text
> True False True True False
> [] [] [{'n': 2}] [{'n': 1}]
> ```
>
> - `b = a` 让两个名字指向同一个列表。普通变量赋值对整数、字符串和列表都遵循名字绑定规则。可变性决定对象能否被原地修改。
> - `c = a.copy()` 创建新的外层列表，保留对原有元素的引用。因此 `a is c` 为假，`a[0] is c[0]` 为真。
> - `d = deepcopy(a)` 在本例中复制了列表和字典。改动前 `a == d` 为真，`a[0] is d[0]` 为假。
> - `c[0]["n"] = 2` 修改了共享的字典，`a`、`b`、`c` 都能看到变化。`b.clear()` 清空了 `a` 和 `b` 共用的列表。`c` 的列表仍保留对该字典的引用，`d` 不受影响。

## 4　边界条件

```python
def recent(xs, count):
    return xs[-count:]
```

1. 调用 `recent(["A", "B", "C"], 0)` 会返回什么？解释切片起点是怎么算出来的。
2. 重写这个函数。输入 `xs` 是列表，`count` 是整数。按原顺序返回末尾 `count` 项，结果是新列表，原列表不变。可以取零项或全部，空列表也要支持。数量为负或超过列表长度时抛 `ValueError`。
3. 若改成用整数 `index` 读取单个元素，下标从 0 开始，禁止负下标。写出 `index` 和 `count` 各自的合法范围，用 `len(xs)` 表示上界。

> [!success]- 核对 · 原函数、修订实现和合法范围
> 原函数返回 `["A", "B", "C"]`。因为 `-0 == 0`，切片等价于 `xs[0:]`。
>
> ```python
> def recent(xs: list, count: int):
>     if count < 0 or count > len(xs):
>         raise ValueError("count out of range")
>
>     return xs[-count:] if count > 0 else []
> ```
>
> 题设禁止负下标，因此 `0 <= index < len(xs)`。数量允许取零和取全部，因此 `0 <= count <= len(xs)`。空列表没有合法下标，取零项合法。
>
> **适用范围**　修订后的 `recent(xs, 0)` 返回 `[]`。两版消息管理器对已有会话调用 `get_messages("S", 0)` 都会抛 `ValueError`。

## 5　软件设计

本题给出独立的设计需求，接口行为以题设为准。聊天程序按时间从旧到新保存完整历史，发给模型时只取最近 10 条，不足时全取。当前业务代码直接创建 `MemoryStore()`。消息可变，调用方修改写入时的原对象或查询返回的对象，都不能改变已存历史。

用几句话说明你的方案。可以用函数或类，无需写完整实现。

- **职责与依赖**　谁保存历史，谁选择消息，业务代码依赖什么，谁选定具体存储？结合“修改发送条数”和“换成数据库”两次独立变化，说明如何体现单一职责原则（SRP）和依赖倒置原则（DIP）。
- **数据所有权**　写入和查询时，你分别怎样防止外部改动影响历史？
- **返回值**　`clear_messages(session_id)` 清空历史并保留会话。空会话也能清空，会话不存在时抛 `KeyError`。界面只能用这一次调用的返回值显示清掉了多少条。你选什么返回类型？空会话返回什么？为什么？

> [!success]- 订正 · 沿用 AgentContext 的一种可行设计
> **职责划分**　存储组件负责保存完整历史。`MessageManager` 负责选出要发给模型的消息，`AgentContext` 协调两者。调整发送条数只改选择规则，存储方式改变只需更换存储实现和相应的装配代码。两种变化可以独立发生，体现单一职责原则。
>
> **依赖方向**　业务层通过 `BaseMemoryStore` 声明所需操作。`LocalMemoryStore` 和数据库实现都可以满足这个接口，启动时再选定具体实现并传入。这体现了依赖倒置原则。以下用 `Protocol` 表达接口，只展示业务层和依赖关系。
>
> ```python
> from typing import Protocol
>
> class BaseMemoryStore(Protocol):
>     def get(self, session_id: str) -> list: ...
>     def update(self, session_id: str, messages: list) -> None: ...
>
> class MessageManager:
>     def select(self, history: list) -> list:
>         return history[-10:]
>
> class AgentContext:
>     def __init__(self, message_manager: MessageManager, memory_store: BaseMemoryStore):
>         self.message_manager = message_manager
>         self.memory_store = memory_store
>
>     def for_model(self, session_id: str) -> list:
>         history = self.memory_store.get(session_id)
>         return self.message_manager.select(history)
> ```
>
> **数据所有权**　写入时存储组件保存独立副本，读取时交给调用方独立副本。对本题的可变消息，内存实现可以在两个边界做深拷贝。只复制外层列表，消息本身仍可能共享。
>
> **返回值**　`clear_messages` 返回 `int`，界面可直接显示实际清除条数。已有会话清空后仍保留，原本为空返回 `0`。不存在的会话按题设抛 `KeyError`。两版练习代码的真实行为见[任务一说明](README.md)。

## 6　测试与调试

**你负责给别人写的删除函数设计测试。** 假设 `remove_at(xs, index)` 已导入。无需找源码、实现函数或运行测试。

函数按从 0 开始的整数下标删除一项。成功时，它返回被删的值，同时修改原列表，剩余元素顺序不变。下标为负或超出末尾时，它抛出 `IndexError`，原列表不变。

例如，若 `xs = ["红", "黄", "蓝"]`，调用 `remove_at(xs, 1)` 后，返回值是 `"黄"`，此时 `xs` 是 `["红", "蓝"]`。测试时要分别检查这两件事。

### 第一步　给正确的函数设计四个边界测试

每行从全新的 `xs = ["A", "B", "C"]` 开始。分别测试第一个、最后一个合法下标和两侧刚好越界的下标。每例写出输入、返回值或异常、调用后的列表。

旧版本删除最后一项时会误抛 `IndexError`。把能发现这个错误的那一行写成回归测试。调用一次函数，用 `assert` 分别检查返回值和原列表。

> [!success]- 核对 · 正确函数的预期
> | 位置 | index | 预期返回值或异常 | 预期剩余列表 |
> | --- | --- | --- | --- |
> | 第一个合法下标 | `0` | `"A"` | `["B", "C"]` |
> | 最后一个合法下标 | `len(xs) - 1`，即 `2` | `"C"` | `["A", "B"]` |
> | 下界外一位 | `-1` | `IndexError` | `["A", "B", "C"]` |
> | 上界外一位 | `len(xs)`，即 `3` | `IndexError` | `["A", "B", "C"]` |
>
> `len(xs) - 2` 指倒数第二项。上界外一位应从最后一个合法下标向后数一位。

> [!example]- 教练补充 · 删除末项的回归测试
> ```python
> xs = ["A", "B", "C"]
> result = remove_at(xs, len(xs) - 1)
> assert result == "C"
> assert xs == ["A", "B"]
> ```

### 第二步　变异测试

对以下两个版本分别应用第一步的四个测试。每次只引入一处错误，越界行为不变。

- **甲**　成功删除后，列表变化正确，函数总是返回 `None`。
- **乙**　先读出指定下标的值，再从头找，删掉第一个等于这个值的元素。返回值正确。

如果能发现错误，指出哪一行的哪项检查会失败。如果四行全都通过，换一组列表和下标，写出预期结果与变异版本实际结果的差异。

> [!success]- 核对 · 固定测试预期，比较两个版本
> 下表给出按题设推演的**实际行为**。每格依次列出返回值或异常、调用后的列表。测试预期始终取自第一步。
>
> | index | 甲的行为 | 乙的行为 |
> | --- | --- | --- |
> | `0` | `None`，`["B", "C"]` | `"A"`，`["B", "C"]` |
> | `2` | `None`，`["A", "B"]` | `"C"`，`["A", "B"]` |
> | `-1` | `IndexError`，`["A", "B", "C"]` | `IndexError`，`["A", "B", "C"]` |
> | `3` | `IndexError`，`["A", "B", "C"]` | `IndexError`，`["A", "B", "C"]` |
>
> **甲**　两个合法下标的返回值检查都会失败。看到 `None` 只能确认返回值不符合约定，不能据此确定源码漏写了 `return`。
>
> **乙**　前四例都通过，因为原列表中每个值只出现一次。让两个 `"A"` 之间隔一个 `"B"`，再指定删除第二个 `"A"`，就能观察到顺序差异。
>
> ```python
> xs = ["A", "B", "A", "C"]
> result = remove_at(xs, 2)
> assert result == "A"
> assert xs == ["A", "B", "C"]
> ```
>
> 正确版本和乙都返回 `"A"`。乙删除首个 `"A"`，留下 `["B", "A", "C"]`，因此第二条断言失败。完整列表比较同时检查长度、内容和顺序。

---

## 本轮复盘

以下记录首次作答时的表现。上面的订正已吸收评审意见，教练补充的示例仍需独立复测。

| 领域 | 已有证据 | 还要巩固 |
| --- | --- | --- |
| 数据结构 | 正确区分把列表整体追加和展开 | 直接迭代字典得到键 |
| 类型系统 | 运行过三种构造调用 | 分清字段的实际类型和类型标注，独立写角色转换 |
| 对象模型 | 五个相等性和身份判断正确 | 区分改动共享元素和清空外层列表 |
| 边界条件 | 自己写的 [recent](test.py) 通过教练 25 组临时复测 | 分别推导下标与数量的上界 |
| 软件设计 | 尝试了存储抽象和构造时传入依赖 | 解释职责变化、读写隔离和具体实现的选择 |
| 测试与调试 | 识别甲的返回值问题，提示后为乙构造了反例并改用完整列表比较 | 独立重写越界用例和删除末项的回归测试 |

**复测范围**　教练用 Python 3.13.15 临时检查 `recent`。列表长度 n 从 0 到 4，每个长度分别取 `count = -1` 至 `n + 1` 的整数，含两端。15 组合法输入和 10 组非法输入均符合约定。这些用例没有内置在 `test.py` 中。

下一项是 [Day 0 任务二 · 异步任务执行](README.md)。

---

## 相关笔记

- [[Day0-异步编程自测|任务二 · 异步编程自测]]
- [[Day0-编程基础速查|Day 0 编程基础速查 · 六题参考答案]]
- [[Python_dataclass详解|Python dataclass]]
