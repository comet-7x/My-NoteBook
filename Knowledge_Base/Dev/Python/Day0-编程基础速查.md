---
title: Day 0 编程基础速查
date: 2026-12-24
tags: [Dev, Python]
aliases: [Day 0 任务一参考答案, 消息历史管理器复习速查]
---

# Day 0 · 编程基础速查

**Python 3.13 · 六题参考答案**　设计题给出一种可行方案。接口的边界行为以各题约定为准。

| 要查什么 | 先记住这一句 |
| --- | --- |
| [[#1 追加与展开]] | `append` 放入一个对象，`extend` 逐个放入迭代得到的元素。 |
| [[#2 类型与校验]] | 类型标注不会自动把字符串转成枚举。 |
| [[#3 赋值与拷贝]] | 先找被改动的对象，再看谁还引用它。 |
| [[#4 下标与数量]] | 长度为 n 的非空列表，最后一个位置是 n−1，最多能取 n 项。 |
| [[#5 消息管理器设计]] | 存完整历史，按需选择发给模型的部分。 |
| [[#6 边界与变异测试]] | 返回值和操作后的状态要分开验证。 |

## 1 追加与展开

设 `a = {"id": 7, "name": "Ada"}`，`b = {"id": 8, "name": "Bo"}`。下表每行从新的 `out = []` 开始。

| 操作 | 结果 | 首项类型 |
| --- | --- | --- |
| `out.append([a, b])` | `[[a, b]]` | `list` |
| `out.extend([a, b])` | `[a, b]` | `dict` |
| `out.append(a)` | `[a]` | `dict` |
| `out.extend(a)` | `["id", "name"]` | `str` |

直接迭代字典得到键。看到多一层列表，先查传入的对象本身是否已经是列表，再查外面有没有又包一层 `[]`。

## 2 类型与校验

原题的 `Message` 是普通 dataclass，字段为 `role: Role` 和 `content: str`，没有校验逻辑。下表看的是运行时的具体类型。

| 构造表达式 | role | content | 异常 |
| --- | --- | --- | --- |
| `Message(Role.USER, "Hi")` | `Role` | `str` | 无 |
| `Message(Role.USER.value, 7)` | `str` | `int` | 无 |
| `Message("guest", "Hi")` | `str` | `str` | 无 |

**构造时校验角色**　可以让 `__post_init__` 显式转换。下面只校验角色。

```python
from dataclasses import dataclass
from enum import StrEnum

class Role(StrEnum):
    USER = "user"

@dataclass
class Message:
    role: Role
    content: str

    def __post_init__(self) -> None:
        self.role = Role(self.role)
```

运行时传入 `"user"` 或 `Role.USER` 都得到 `Role.USER`，传入 `"guest"` 抛 `ValueError`。静态检查器仍按 `role: Role` 检查调用。若接口明确接收外部字符串，也可先在输入边界用 `Role(raw_role)` 转换。

`print(Role.USER)` 显示 `user`，`print([Role.USER])` 显示 `[<Role.USER: 'user'>]`。前者使用字符串表示，列表展示元素的 `repr`。用 `type(x)` 确认类型，用 `.value` 取底层值。

## 3 赋值与拷贝

`is` 比较对象身份，`==` 比较相等性。对这里的列表，`==` 检查长度和各位置的值。

```python
from copy import deepcopy

a = [{"n": 1}]
b = a
c = a.copy()
d = deepcopy(a)
```

```text
a ─┐
   ├─→ 列表 1 ─┐
b ─┘           ├─→ 字典 1 {"n": 1}
c ───→ 列表 2 ─┘
d ───→ 列表 3 ───→ 字典 2 {"n": 1}
```

初始时 `a is b`、`a[0] is c[0]`、`a == d` 为真。`a is c`、`a[0] is d[0]` 为假。

| 依次执行 | a 和 b 各自看到 | c | d |
| --- | --- | --- | --- |
| `c[0]["n"] = 2` | `[{"n": 2}]` | `[{"n": 2}]` | `[{"n": 1}]` |
| `b.clear()` | `[]` | `[{"n": 2}]` | `[{"n": 1}]` |

第一步改字典 1，第二步清空列表 1。列表 2 仍然引用字典 1。只需隔离增删、排序时，浅拷贝通常够用。还要隔离内部可变对象的修改时，考虑深拷贝、重建对象或使用不可变数据。

## 4 下标与数量

本题禁用负下标，单项位置满足 `0 <= index < len(xs)`。取末尾若干项允许取空或取全部，数量满足 `0 <= count <= len(xs)`。空列表没有合法位置，合法数量只有 0。

`-0 == 0`，所以 `xs[-0:]` 取全部，`xs[:0]` 取空。原函数调用 `recent(["A", "B", "C"], 0)` 会得到整个列表。按题意改成下面的写法。

```python
def recent(xs: list, count: int) -> list:
    if count < 0 or count > len(xs):
        raise ValueError("count out of range")
    return xs[-count:] if count > 0 else []
```

结果是新列表，内部元素仍可共享。**同样传 0，先看接口约定**。这里的 `recent` 返回 `[]`。任务一两版 `get_messages` 对已有会话都抛 `ValueError`，新版 `delete_messages` 返回 `0` 且不删除。

## 5 消息管理器设计

- **单一职责（SRP）**　存储组件保存完整历史，上下文选择函数从按时间排列的历史中取 `history[-10:]`。改发送条数只改选择规则，换数据库不必改这条规则。
- **依赖倒置（DIP）**　业务层定义所需的存储接口，内存和数据库实现都遵守该接口。程序入口选定具体实现，传给业务组件。
- **数据所有权**　写入时隔离调用者手中的原对象，读取时隔离返回对象。对可变消息，内存存储可在两个边界分别深拷贝。只复制外层列表仍会共享消息对象。

**清空历史和删除会话要分清。** 设计题需要显示清掉的条数，选 `int`。已有空会话返回 `0`，缺失会话按题意抛 `KeyError`。

| 场景 | 已有会话含 n 条消息 | 会话不存在 |
| --- | --- | --- |
| 设计题 `clear_messages(s)` | 保留会话，返回 n | `KeyError` |
| 旧版 `MessageManager.clear_all_messages(s)` | 删除会话，返回 `None` | 返回 `None` |
| 新版 `NewMessageManager.delete_messages(s)`，省略数量 | 保留会话，返回 n | 返回 `0` |
| 新版 `NewMessageManager.delete_session(s)` | 删除会话，返回 `True` | 返回 `False` |

## 6 边界与变异测试

`remove_at(xs, index)` 按位置原地删除一项并返回被删的值。本题禁止负下标。每行都以 `["A", "B", "C"]` 开始。

| 下标 | 返回值或异常 | 调用后的列表 |
| --- | --- | --- |
| `0` | `"A"` | `["B", "C"]` |
| `2` | `"C"` | `["A", "B"]` |
| `-1` | `IndexError` | `["A", "B", "C"]` |
| `3` | `IndexError` | `["A", "B", "C"]` |

**回归测试**固定复现曾经出现的错误。旧版误拒绝最后一个合法下标。以下两段均假设已导入题设函数。

```python
xs = ["A", "B", "C"]
result = remove_at(xs, len(xs) - 1)
assert result == "C"
assert xs == ["A", "B"]
```

**变异测试**固定预期，只改变实现。正确版本通过，变异版本失败，说明测试检出了这个变异。上表的合法用例能检出甲，但元素互不相同，无法区分按位置删除和按值删除。让两个相同值之间隔一个不同值。

```python
xs = ["A", "B", "A", "C"]
result = remove_at(xs, 2)
assert result == "A"
assert xs == ["A", "B", "C"]
```

| 实现 | 实际返回 | 实际剩余列表 | 检出的错误 |
| --- | --- | --- | --- |
| 正确 | `"A"` | `["A", "B", "C"]` | 两项都通过 |
| 甲，成功后返回 `None` | `None` | `["A", "B", "C"]` | 返回值错误 |
| 乙，删掉首个同值元素 | `"A"` | `["B", "A", "C"]` | 顺序错误 |

---

## 相关笔记

- [[Day0-编程基础自测|Day 0 编程基础自测与订正]]
- [[Day0-异步编程速查|任务二 · 异步编程速查]]
- [[Python_dataclass详解|dataclass 的构造与相等比较]]
- [[从漏掉的第三页理解循环不变式|用循环不变式检查 extend 和 clear 前后的列表]]
- [[从切片预览理解闭包晚绑定|默认参数保存了字典，后来改字段会怎样？]]
