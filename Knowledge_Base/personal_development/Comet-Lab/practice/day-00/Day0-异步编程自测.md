---
title: Day 0 异步编程自测
date: 2026-12-26
tags: [Dev, Python, Comet-Lab]
aliases: [Day 0 任务二复盘与自测]
---

# Day 0 · 异步编程自测

## 这次在哪里卡住了

| 练习中实际遇到的现象 | 要复习的知识 | 自测 |
| --- | --- | --- |
| 第一批请求交给 `gather` 时遇到参数错误，后来又分不清列表里装的是什么 | 参数展开、协程函数、协程对象、Task、结果顺序 | [[#1　提交一批请求\|第 1 题]] |
| B 跑满了两秒，结果列表里出现了 `wait_for` 协程，退出时还收到了警告 | 参数求值、`await`、`return`、超时控制 | [[#2　等了一次以后拿到什么\|第 2 题]] |
| 明明写了并发上限 2，实测仍有 5 条请求同时执行 | 信号量的共享范围、许可的持有时间、峰值并发 | [[#3　两个名额限制了谁\|第 3 题]] |
| 日志中的两个时钟读数相差很大，另一次 E 还在排队就超时了 | 计时基准、相对时间、排队与执行、名额交接 | [[#4　重建一条时间线\|第 4 题]] |
| 一条请求超时后，整批记录没收齐。成功和异常分支还重复写了计时代码 | 异常传播、任务取消、`try` / `except` / `finally`、职责划分 | [[#5　单条失败之后\|第 5 题]] |
| 明明发生了超时，按状态却筛不到记录。加了新示例后，旧示例又返回了字符串列表 | 状态与结果、接口一致性、回归测试、变异测试 | [[#6　回归测试与变异测试\|第 6 题]] |

**这次要验证什么**　原练习的四请求版和五请求版都已跑通。参数展开、相对计时和超时调用曾借助提示或局部示例。这次换一组输入，看看自己能否独立解释、推演和写出关键部分。

## 怎么做

- 六题互相独立。先做第 1 题，可以分几次完成。直接填表或写在各题的「我的作答」下，写代码也可以另存并在这里留下文件名。
- 使用 Python 3.13，已导入 `asyncio` 和 `time`。每次推演从全新对象开始，使用默认任务调度。时间单位为秒，纸上推演忽略调度和清理耗时，等待期间其他任务可以运行。
- 第 1～4 题先推演，再按需运行。第 5 题写一个小函数，第 6 题写测试。可以查文档，卡住时记下最后能确定的一步。做完后标一下哪些地方查过资料或用过提示。

## 1　提交一批请求

先推演 `asyncio.run(batch())` 的返回值或异常，再按需运行核对。忽略退出时的警告。若要运行，请在脚本开头加上 `import asyncio`。

```python
async def batch():
    done = []

    async def read(name, delay):
        await asyncio.sleep(delay)
        done.append(name)
        return name.lower()

    jobs = [read("X", 0.3), read("Y", 0.1)]
    values = await asyncio.gather(jobs)
    return done, values

asyncio.run(batch())
```

1. 刚执行完 `jobs = ...` 时，`read` 和 `jobs[0]` 分别是什么？此时 `done` 里有什么？
2. 原样运行会返回什么，或抛出哪类异常？说明 `gather` 收到几个位置参数，每个是什么。
3. 只改 `values = ...` 这一行，继续用 `gather` 让两次读取并发完成。写法要适用于任意长度的 `jobs`。写出改后的这一行、最终的 `done` 和 `values`，分别解释两个列表的顺序。
4. 另起一次实验，把第一个元素改为 `asyncio.create_task(read("X", 0.3))`。在列表刚构造完、还未执行下一行时，这个元素的类型和调度状态与原版有何不同？第 3 问是否必须做这一步？

**我的作答**
1. 刚执行完 `jobs = ...` 时，`read` 没有加`()`，那么是协程函数（Coroutine Function）， `jobs[0]` 是一个协程对象；此时`done`依然是空列表
2. 原样运行会报错`TypeError`，`gather`接受多个可等待对象（Awaitable），其中包括协程对象和 Task，此时传入的是一个列表，需要使用`*`解开列表推导式,正确做法是`asyncio.gather(*jobs)`
3. 做法为`values = await asyncio.gather(*jobs)`；`done`为`["Y", "X"]`；`values`为`["x", "y"]`，因为`done`的顺序由`asyncio.sleep`后的`append()`决定，而`values`的顺序由`asyncio.gather`传入的顺序决定
4. 第一个元素改为 `asyncio.create_task(read("X", 0.3))`时，此时`jobs`是：

| 版本  | 对象                                    | `jobs[0]` | `jobs[1]` |
| --- | ------------------------------------- | --------- | --------- |
| 原版  | `read("X", 0.3)`                      | Coroutine | Coroutine |
| 修改后 | `asyncio.create_task(read("X", 0.3))` | Task      | Coroutine |

## 2　等了一次以后拿到什么

```python
async def fetch():
    await asyncio.sleep(0.8)
    return "OK"

async def relay():
    return asyncio.wait_for(fetch(), timeout=0.2)
```

本题只在纸上推演。在一个正在运行的异步函数里执行 `x = await relay()`。从执行这行开始计时，在赋值完成或抛出异常时观察，不再等待或调度 `x`。分别考虑下面两版，乙只替换甲的返回语句。

- **甲**　保留原代码。
- **乙**　改为 `return asyncio.wait_for(await fetch(), timeout=0.2)`。

| 版本  | 传给 wait_for 的第一个实参是什么 | 观察时 fetch 已执行到哪一步 | x 的值或对象类型，若未赋值则写出异常 | 到观察时约经过几秒 |
| --- | --------------------- | ----------------- | ------------------- | --------- |
| 甲   | 一个协程对象                | 等待执行              | 超时报错                | 0.2s      |
| 乙   | 协程对象的返回值OK            | 已经返回结果            | OK                  | 0.8s      |

再写第三版。只改 `relay` 的返回语句。调用方仍只执行一次 `await relay()`，要求 `fetch` 在 0.2 秒内完成时交回它的业务结果，超过限额则及时中止并向调用方抛出超时异常。解释这一版里谁在等待谁。

最后假设甲和第三版各自的返回语句都放在 `async with gate` 中，`gate` 是一个有空位的信号量。比较两版释放许可时 `fetch` 的执行进度。

**我的作答**
```python
import asyncio

limit = asyncio.Semaphore(1)

async def fetch():
    await asyncio.sleep(0.8)
    return "OK"

async def relay_old():
	# 甲
	return asyncio.wait_for(fetch(), timeout=0.2)

async def relay_old_1():
	# 乙
	return asyncio.wait_for(await fetch(), timeout=0.2)

async def relay():
	try:
	    return await asyncio.wait_for(fetch(), timeout=0.2)
	except TimeoutError:
		raise TimeoutError("request timeout after 0.2s")

async def relay_gate(gate: asyncio.Semaphore = asyncio.Semaphore(1)):
	async with gate:
		try:
		    return await asyncio.wait_for(fetch(), timeout=0.2)
		except TimeoutError:
			raise TimeoutError("request timeout after 0.2s")

async def main():
	x = await relay_gate(limit)
	return x

res = asyncio.run(main())
```
这一版；`main()`在等`relay`，`relay`在等`asyncio.wait_for`，`asyncio.wait_for`在等`fetch()`;
两版释放许可时 `fetch` 的执行进度相等，因为后者此时是在一个有空位的信号量下运行
补充理解：

| 返回语句                                                | 约何时释放许可 | 释放时 fetch 处于什么状态 | 调用方收到的结果       |
| --------------------------------------------------- | ------- | ---------------- | -------------- |
| `return asyncio.wait_for(fetch(), 0.2)`             | 0.0s    | 尚未执行             | 协程对象           |
| `return await asyncio.wait_for(fetch(), 0.2)`       | 0.2s    | 已被取消             | `TimeoutError` |
| `return await asyncio.wait_for(await fetch(), 0.2)` | 0.8s    | 正常完成             | `TypeError`    |


## 3　两个名额限制了谁

下面的 `send` 从进入函数体到返回都占用一次模拟服务。任何时刻，仍在服务中的请求数就是当时的并发数。

```python
async def send():
    await asyncio.sleep(0.3)

async def batch(gate):
    async with gate:
        await asyncio.gather(send(), send(), send(), send())
```

1. 在异步函数里执行一次 `await batch(asyncio.Semaphore(2))`。这个批次总共申请几次许可？服务的峰值并发和整批耗时各是多少？
2. 现在要让四个请求都能提交，服务最多同时处理两个，有空位就补上。用文字或图说明谁共享许可、每次从哪一刻持有到哪一刻。再写出此时的峰值与总耗时。
3. 沿用你第 2 问的方案，两个批次同时启动，每批四个请求。如果两批各自新建一个初值为 2 的信号量，服务合计峰值是多少？如果两批共用同一个初值为 2 的信号量呢？

**我的作答**
1. 申请1次；峰值并发为4；整批耗时为0.3s
2. `send`共享同一个信号量对象，从0.0s到0.3s共享一次，从0.3s到0.6共享一次，峰值为2，此时的总耗时为0.3s，整批总耗时为0.6s
3. 分开时，峰值为4，总耗时为0.6s；共用时，峰值为2，总耗时为1.2s

## 4　重建一条时间线

**先检查日志。** 某批请求留下了三个读数。下列数字都以秒为单位，没有其他时钟校准信息。

| 事件       | 读数来源                  |            读数 |
| -------- | --------------------- | ------------: |
| 批次提交     | `time.perf_counter()` |        830.20 |
| 某条请求实际开始 | `time.perf_counter()` |        830.85 |
| 该请求结束    | `time.time()`         | 1798000001.40 |

以批次提交为零点。相对开始、相对结束、实际执行耗时，哪些能由现有信息算出？能算的写数值，其余说明理由。如果只能在表中某个事件发生时补采一个读数，你会选哪个事件、用哪个函数？

**再推演一批新请求。** 以下数据与上面的日志无关。P、Q、R、S、T 都在第 0 秒提交，按表中顺序排队。有两个名额，有空位就立即启动下一条。每条只执行一次，取得名额后才开始消耗自己的限额。到达限额仍未完成就立即中止。正常完成、抛出异常或超时都会立即释放名额，其他请求照常执行。

| 请求  | 未中止时的耗时 | 超时限额 | 如果执行到自然结束         |
| --- | ------: | ---: | ----------------- |
| P   |     0.9 |  1.2 | 返回结果              |
| Q   |     0.2 |  0.6 | 抛出 `RuntimeError` |
| R   |     1.2 |  0.4 | 返回结果              |
| S   |     0.5 |  0.7 | 返回结果              |
| T   |     0.1 |  0.3 | 返回结果              |

填写下表。起止时间相对于批次提交时刻，最终状态写成功、失败或超时。另写出整批耗时，指出一段恰有两条请求同时处理的时间区间，以及这两条请求的 ID。

| 请求  | 实际开始 | 实际结束 | 实际处理了多久 | 最终状态 |
| --- | ---- | ---- | ------- | ---- |
| P   | 0.0s | 0.9s | 0.9     | 成功   |
| Q   | 0.0s | 0.2s | 0.2s    | 失败   |
| R   | 0.2s | 0.6s | 0.4s    | 超时   |
| S   | 0.6s | 1.1s | 0.5s    | 成功   |
| T   | 0.9s | 1.0s | 0.1s    | 成功   |

**只改一个条件**　只有 S 从提交时就开始消耗限额，哪怕还在排队，额度用尽也立即结束。其余规则不变。S 会在何时、以什么状态结束？T 的开始时间会怎样变化？

**我的作答**
1. 相对开始可以算出，因为批次提交和某条请求实际开始都是使用`time.perf_counter()`来获取时间，该请求结束使用的是`time.time()`，不是同一个计数方式，结果为：0.65s，如果要计算其余时间，需要将该请求结束的计算方式更新为`time.perf_counter()`
2. 恰有两条请求的时间区间为`[0.0s, 0.2s)`,ID为P和Q
```
时间    0.0      0.2      0.6      0.9     1.0   1.1
        │        │        │        │       │     │
名额 1  ├──────────── P ────────────┤── T ──┤
名额 2  ├── Q ───┤── R ───┤──────── S ───────────┤
```
1. 整批耗时为1.1s
2. 如果从提交整批请求开始时，S就开始计时，那么S实际是0.6s开始真正执行，此时因为bug，它已经消耗了0.6s，而留给它的超时时限为0.7s，那么此时S真实可以执行的时间只有0.1s，但是S本身的执行时间需要0.5s，那么在0.7s秒时，会超时报错，此时T的开始时间变为0.7s
## 5　单条失败之后

### 先解释一次中断

两条请求同时开始。`quick()` 等 0.1 秒后抛出 `RuntimeError`，`slow()` 等 0.5 秒后返回字符串。两者都用 `asyncio.sleep` 等待，都不捕获异常或取消。主协程执行 `await asyncio.gather(quick(), slow())`，使用默认参数。

两个脚本都只执行 `asyncio.run(main())`。分别写出主协程在约第 0.1 秒观察到什么，`slow` 最终能否正常返回。若它被取消，指出是谁在什么时刻发起了取消。

- **甲**　主协程不处理异常。
- **乙**　主协程在这次 `await` 外捕获 `RuntimeError`，随后执行 `await asyncio.sleep(0.6)` 才正常退出。没有其他代码取消任务。

### 再独立写一个函数

写一个异步函数 `record(name, operation, budget, origin)`。调用方已经安排好排队和并发名额，每次取得名额后调用它一次。只写单条请求的处理，不需要写批次调度。

- `name` 是字符串。`operation` 是无参异步函数，每条请求只调用一次。它可能正常返回任意值（包括 `None`），也可能抛出 `RuntimeError`。模拟操作在等待时可以被中止，不会自行抛出 `TimeoutError`。
- `budget` 是正数，从本次处理开始计时。到达限额仍未完成时要中止操作，不能等它自然结束。`origin` 是批次提交时的 `time.perf_counter()` 读数，或 `None`。
- 正常完成、业务异常和超时都要交回同一结构的记录。调用方仅靠这条记录就能取得名称、相对开始、相对结束、实际执行耗时、状态和返回值或具体原因。状态用三个固定值，自行命名。没有批次起点时，两个相对时间都要明确表示缺失，实际耗时仍可用。
- 时间用数值表示，不要求输出日志。只处理上面约定的情况，其他异常继续交给调用方。

请附一句说明，操作中途结束时，哪些信息仍能被记录？代码里哪一段保证了这一点？

**我的作答**
1. 甲：`asyncio.gather()`在约第 0.1 秒观察到`quick()`函数抛出`RuntimeError`，`asyncio.gather()` 立即把异常传播给 `main()`，此后`asyncio.gather()`不再处理异常，不会取消`slow`的执行 ，但是因为主协程没有捕获异常，所以主协程在收到异常后会立刻退出主事件循环，此时，`slow()` 还在 `sleep(0.5)`，所以它会被事件循环关闭流程取消，最终 `slow()` 的状态是 `cancelled`。乙：因为主协程捕获 `RuntimeError`，随后执行 `await asyncio.sleep(0.6)` 才正常退出，`slow()` 只需 `sleep(0.5)`，低于等待的退出事件，所以`slow()` 正常完成返回字符串。
2. 第二题：
```python
async def record(name, operation, budget, origin):
    start_time = time.perf_counter()
    result = None
    error = None
    status = "failed"
    try:
        result = await asyncio.wait_for(operation(), budget)
        status = "success"
    except asyncio.TimeoutError:
        error = f"request {name} timeout after {budget}s"
        status = "timeout"
    except RuntimeError as exc:
        error = f"request {name} failed: {exc}"
    finally:
        end_time = time.perf_counter()
        runtime = end_time - start_time
        relative_start = (start_time - origin) if origin is not None else None
        relative_end = (end_time - origin) if origin is not None else None
    return {
        "name": name,
        "result": result,
        "error": error,
        "status": status,
        "runtime": runtime,
        "relative_start": relative_start,
        "relative_end": relative_end,
    }
```

操作中途结束时，如果不是其他异常，那么会返回return里面的所有字段，由finally来兜底，如果是其他异常，那么没有返回值。
> `finally` 保证执行计时代码。未处理的异常继续向外传播时，函数不会执行最后的 `return`，调用方也就拿不到结构化记录。

## 6　回归测试与变异测试

你负责验收别人的批处理函数。本题有自己的接口约定，不依赖第 5 题。假设异步测试里已经执行了一次 `rows = await check_batch()`。只需写检查 `rows` 的代码，无需实现或运行 `check_batch`。

本次固定输入是两项工作。`scan` 正常完成，业务返回值为 `None`。`sync` 在 0.5 秒限额处被中止。接口约定如下。

- `rows` 是列表，顺序任意。每项工作恰有一条字典记录，必须含 `id`、`state`、`detail` 三个字段，可以有其他字段。
- 正常完成时 `state` 是 `"ok"`，`detail` 保留原始返回值。超时时 `state` 是 `"late"`，本次 `detail` 必须是 `"超过 0.5 秒"`。

1. 写一组 Python 断言检查上述约定。只需覆盖两种合法顺序和下表四种变化。合法结果都应通过，错误版本应触发断言失败，避免先发生取值错误。
2. 用同一组断言分别检查四个版本。每次只引入表中所述的一处变化，原本的记录顺序固定为 `scan`、`sync`。在第三列写出最先失败的断言及原因。若某版全部通过，补充检查并重试。

| 版本 | 实际发生的变化 | 最先失败的断言及原因 |
| --- | --- | --- |
| 甲 | 又调用了旧函数，返回 `["scan", "sync"]` | `assert isinstance(r, dict)`。列表长度是 2，第一关通过。第一轮取到的 `r` 是字符串 `"scan"`，类型检查失败，程序还没调用 `r.keys()`。 |
| 乙 | `scan` 被标成 `"late"`，其余字段保持原样 | `assert r["state"] == "ok"`。程序根据 `id` 进入 `scan` 分支。该分支要求状态为 `"ok"`，实际却是 `"late"`。 |
| 丙 | `sync` 把原因写进 `state`，`detail` 变成 `None` | `assert r["state"] == "late"`。`sync` 的状态实际是 `"超过 0.5 秒"`。这条断言先失败，下一行检查 `detail` 的断言没有执行。 |
| 丁 | 两条记录都正确，但列表末尾多了一条完全相同的 `sync` 记录 | `assert len(rows) == 2`。重复的记录使列表长度变成 3，程序在进入第一个循环前就停了。 |

**我的作答**
```python
required_fields = ["id", "state", "detail"]

assert len(rows) == 2

for r in rows:
    assert isinstance(r, dict)
    keys = r.keys()
    assert all(field in keys for field in required_fields)

for r in rows:
    if r["id"] == "scan":
        assert r["state"] == "ok"
        assert r["detail"] == None
    if r["id"] == "sync":
        assert r["state"] == "late"
        assert r["detail"] == "超过 0.5 秒"
```

**怎样找出第一条失败的断言？** 每次只换一份 `rows`，从头执行。先看列表长度，再逐条检查类型和字段。所有记录都通过后，第二个循环才按 `id` 检查状态和详情。遇到第一个结果为假的断言时，Python 抛出 `AssertionError`，本次检查到此结束。

**怎样看缩进？** 每深入一层就多缩进 4 个空格。第二个循环里的两个 `if` 都缩进 4 个空格，表示它们同属 `for`。各自下面的断言缩进 8 个空格，只有对应的 `if` 条件成立时才执行。

---

## 相关笔记

- [Day 0 练习单与任务二原题](README.md)
- [[Day0-编程基础自测|任务一 · 编程基础自测]]
