---
title: Day 0 异步编程速查
date: 2026-12-27
tags: [Dev, Python]
aliases: [Day 0 任务二参考答案, asyncio 并发与超时速查]
---

# Day 0 · 异步编程速查

**Python 3.13 · 六题参考答案**　默认任务调度，单位为秒。纸上推演忽略调度与清理耗时。短例假设已导入 `asyncio` 和 `time`。第 1～3 题中的 `read`、`fetch`、`send` 分别按各节描述执行。

| 要查什么 | 先记住这一句 |
| --- | --- |
| [[#1 提交与收集]] | `gather(*jobs)` 展开参数，结果按传入顺序排列。 |
| [[#2 等一次拿到什么]] | 先算实参，再看谁等待 `wait_for`。外层不会自动把返回的协程再等一遍。 |
| [[#3 并发上限与许可]] | 想限制哪段工作，就让每个请求在执行那段工作时持有一份许可。 |
| [[#4 排队与超时]] | 先定限额从哪一刻开始消耗，再找下一个空位。 |
| [[#5 异常与取消]] | 约定内的失败返回记录，意外异常和取消继续传播。 |
| [[#6 回归与变异测试]] | 固定预期，一次只改一处，找出最先失败的断言。 |

## 1 提交与收集

`read(name, delay)` 等待后将名字追加到 `done`，再返回小写名字。刚构造完 `jobs = [read("X", 0.3), read("Y", 0.1)]` 时，`done == []`。

| 表达式 | 得到什么 | 此刻的调度状态 |
| --- | --- | --- |
| `read` | 协程函数 | 单独引用函数名不会发起调用 |
| `read("X", 0.3)` | 协程对象 | 已创建，尚未调度 |
| `asyncio.create_task(read("X", 0.3))` | Task | 已安排执行。按本题默认调度，当前任务还没让出控制权，X 尚未进入函数体 |

`asyncio.gather(jobs)` 收到 **1 个列表参数**，抛出 `TypeError`。改动一行即可，列表长度可变。

```python
values = await asyncio.gather(*jobs)
```

- `*jobs` 把每个元素分别作为位置参数传入。这里相当于传入两个协程对象，[gather](https://docs.python.org/3.13/library/asyncio-task.html#asyncio.gather) 会自动调度它们，无须先手动创建 Task。
- `done == ["Y", "X"]`，因为 Y 先醒来并追加。`values == ["x", "y"]`，因为 X 排在第一个参数位置。整批约 0.3 秒。

## 2 等一次拿到什么

`fetch()` 等 0.8 秒后返回 `"OK"`。调用方只做一次 `x = await relay()`。下表用 `wait_for` 简写 `asyncio.wait_for`，四行各自从头开始。

| `relay` 的返回语句 | 传给 `wait_for` 的首个实参 | 到观察时 `fetch` 的状态 | 调用方观察到什么 | 约用时 |
| --- | --- | --- | --- | ---: |
| 甲 · `return wait_for(fetch(), 0.2)` | 协程对象 | 未启动 | `x` 是未启动的 `wait_for` 协程 | 0 |
| 乙 · `return wait_for(await fetch(), 0.2)` | 字符串 `"OK"` | 正常完成 | `x` 仍是未启动的 `wait_for` 协程 | 0.8 |
| 第三版 · `return await wait_for(fetch(), 0.2)` | 协程对象 | 因取消退出 | 抛出 `TimeoutError`，`x` 未赋值 | 0.2 |
| 变式 · `return await wait_for(await fetch(), 0.2)` | 字符串 `"OK"` | 正常完成 | 抛出 `TypeError`，`x` 未赋值 | 0.8 |

**先求实参的值，再看调用后有没有等待。** 乙先花 0.8 秒取得字符串，再创建外层协程。到此尚未运行 `wait_for`。变式多等了一次，才会尝试等待字符串并报错。

```python
async def relay():
    return await asyncio.wait_for(fetch(), timeout=0.2)
```

调用方等 `relay`，`relay` 等 `wait_for`，由后者等待并限时执行 `fetch`。换成耗时 0.05 秒的 `fetch`，第三版直接交回 `"OK"`。

**如果返回语句在 `async with gate` 内**，从取得许可起算，离开该块时归还许可。甲在 `fetch` 启动前就归还。第三版先等请求完成或取消收尾，再归还。长请求中，`fetch` 收到 `CancelledError`，调用方收到 `TimeoutError`。若取消清理还要 0.05 秒，许可可能到约 0.25 秒才归还。见 [wait_for 的取消行为](https://docs.python.org/3.13/library/asyncio-task.html#asyncio.wait_for)。

## 3 并发上限与许可

每次 `send()` 耗时 0.3 秒。每批四条，信号量初值为 2。涉及两批时，两批同时启动。

| 许可由谁申请 | 全部请求合计申请次数 | 服务峰值 | 总耗时 |
| --- | ---: | ---: | ---: |
| 一批，整批在 `gather` 外申请 | 1 | 4 | 0.3 |
| 一批，每条请求申请 | 4 | 2 | 0.6 |
| 两批，每条申请，两批各有一个信号量 | 8 | 4 | 0.6 |
| 两批，每条申请，两批共用一个信号量 | 8 | 2 | 1.2 |

```python
async def batch(gate):
    async def one():
        async with gate:
            return await send()

    return await asyncio.gather(*(one() for _ in range(4)))
```

单批调用 `await batch(asyncio.Semaphore(2))`。两批合计最多两个并发时，先建一个 `gate`，再执行 `await asyncio.gather(batch(gate), batch(gate))`。每条请求在进入 `send` 前获取许可，离开时释放。服务有空位就补下一条，不必等待同批另一条也完成。见 [Semaphore](https://docs.python.org/3.13/library/asyncio-sync.html#asyncio.Semaphore)。

## 4 排队与超时

同一批次用同一个 [perf_counter](https://docs.python.org/3.13/library/time.html#time.perf_counter) 时钟。批次提交读数为 830.20，实际开始为 830.85，相对开始为 **0.65 秒**。结束只记了 `time.time()`，缺少换算依据，算不出相对结束和实际耗时。可在结束时再读一次 `perf_counter()`。

```text
批次提交 origin ── 等待许可 ── 开始 start ── 实际执行 ── 结束 end
相对开始 = start - origin      相对结束 = end - origin
实际耗时 = end - start         整批耗时 = 最晚的 end - origin
```

本题全部在 0 秒提交，相对开始也就是排队时长。两份许可，按 P、Q、R、S、T 排队。先拿许可再计限额，**结束 = 开始 + min(自然耗时, 限额)**。还要看自然结束时是返回还是抛错。

| 请求 | 自然耗时 / 限额 | 占用区间 | 实际耗时 | 结果与交接 |
| --- | --- | --- | ---: | --- |
| P | 0.9 / 1.2 | [0.0, 0.9) | 0.9 | 成功，T 接手 |
| Q | 0.2 / 0.6 | [0.0, 0.2) | 0.2 | 先抛 `RuntimeError`，失败，R 接手 |
| R | 1.2 / 0.4 | [0.2, 0.6) | 0.4 | 超时，S 接手 |
| S | 0.5 / 0.7 | [0.6, 1.1) | 0.5 | 成功，最晚结束 |
| T | 0.1 / 0.3 | [0.9, 1.0) | 0.1 | 成功 |

整批 **1.1 秒**。`[0.0, 0.2)` 内只有 P、Q。按 `start <= t < end` 计数，0.2 秒时只算 P、R，交接不重复占位。

**只让 S 从提交计时**　截止时刻是 0.7。排队已用 0.6，只剩 0.1，S 在 0.7 超时。T 提前到 0.7 开始，0.8 完成，最后结束的变成 P，整批 0.9 秒。

## 5 异常与取消

**先看谁抛错，再看谁结束主协程。** `quick` 在 0.1 秒抛出 `RuntimeError`，`slow` 需要 0.5 秒。两者都不拦截取消。

| 脚本 | 约 0.1 秒 | 后续 |
| --- | --- | --- |
| 甲，主协程未捕获 | `await gather(...)` 抛错，`slow` 尚未结束 | `main` 异常退出，`asyncio.run` 在关闭循环前请求取消并等待剩余任务。这里 `slow` 被取消 |
| 乙，捕获后再等 0.6 秒 | 同样抛错，`main` 捕获 | `slow` 在约 0.5 秒正常返回，`main` 在约 0.7 秒退出 |

默认 `gather` 在全部成功时等齐结果，遇到首个异常时立即传播，其他请求可以继续。主协程即使正常提前返回，[运行器清理](https://github.com/python/cpython/blob/3.13/Lib/asyncio/runners.py#L60-L74)也会处理未完成的任务。若希望等待并收集每项结果和异常，可用 `return_exceptions=True`，仍按输入顺序排列。捕获取消时要注意，`except Exception` 捕获不到 `asyncio.CancelledError`。检查返回列表时，`isinstance(x, Exception)` 也会漏掉 [CancelledError](https://docs.python.org/3.13/library/asyncio-exceptions.html#asyncio.CancelledError)。

**单条请求的参考实现**　调用方已取得许可。`operation` 是无参异步函数，题设约定它不会自行抛出 `TimeoutError`，业务错误为 `RuntimeError`。

```python
import asyncio
import time

async def record(name, operation, budget, origin):
    start = time.perf_counter()
    result = error = None
    try:
        result = await asyncio.wait_for(operation(), timeout=budget)
    except TimeoutError:
        status = "timeout"
        error = f"{name} 超过 {budget} 秒"
    except RuntimeError as exc:
        status = "failed"
        error = f"{name} 失败，原因是 {exc}"
    else:
        status = "success"
    finally:
        end = time.perf_counter()
        runtime = end - start

    return {
        "name": name,
        "status": status,
        "result": result,
        "error": error,
        "runtime": runtime,
        "relative_start": start - origin if origin is not None else None,
        "relative_end": end - origin if origin is not None else None,
    }
```

- `operation` 只调用一次。正常返回 `None` 仍是成功，判断状态要读 `status`。业务失败与超时都保留原因、起止信息和耗时。缺少批次起点时两个相对时间为 `None`。
- 意外的 `ValueError` 和外部取消继续传播。[finally](https://docs.python.org/3.13/reference/compound_stmts.html#finally-clause) 仍计算耗时，但不会走到后面的 `return`。如果调用方还需要这些路径的计时，须在清理时另行记录。

**用原练习串起来。** 五个请求按 A～E 排队，共享两个名额。把 `record` 放在 `async with gate` 里等待，排队就不会占用单次请求的限额。

| 请求 | 自然耗时 / 限额 | 实际占用区间 | 结果 |
| --- | --- | --- | --- |
| A | 0.4 / 1.0 | [0.0, 0.4) | 成功，C 接手 |
| B | 2.0 / 1.0 | [0.0, 1.0) | 超时，E 接手 |
| C | 0.3 / 1.0 | [0.4, 0.7) | 业务失败，D 接手 |
| D | 0.9 / 1.5 | [0.7, 1.6) | 成功，整批结束 |
| E | 0.2 / 0.7 | [1.0, 1.2) | 排队 1 秒，执行 0.2 秒，成功 |

原练习用 `request / status / result`，业务失败写 `"error"`。本题用 `name / status / result / error`，业务失败写 `"failed"`。第 6 题另用 `id / state / detail`。

## 6 回归与变异测试

**回归测试**固定曾出错的输入和正确预期，防止旧错重现。**变异测试**保持测试不变，故意改变实现，看测试能否发现变化。本题用四份错误输出模拟四种变异，每次只换一种。

`scan` 成功返回 `None`，`sync` 在 0.5 秒超时。两条记录顺序任意，可有额外字段。下面的加强版在原答上补查列表类型和 ID 组成。得到 `rows` 后调用 `check_rows(rows)`。

```python
def check_rows(rows):
    assert isinstance(rows, list)
    assert len(rows) == 2
    for r in rows:
        assert isinstance(r, dict)
        assert {"id", "state", "detail"} <= r.keys()
        assert isinstance(r["id"], str)

    assert {r["id"] for r in rows} == {"scan", "sync"}
    for r in rows:
        if r["id"] == "scan":
            assert r["state"] == "ok"
            assert r["detail"] is None
        else:
            assert r["state"] == "late"
            assert r["detail"] == "超过 0.5 秒"
```

| 输入 | 首个失败点 | 原因 |
| --- | --- | --- |
| 两种合法顺序 | 都通过 | 按 ID 检查，顺序不限 |
| 甲，字符串列表 | `isinstance(r, dict)` | 第一个元素是字符串，在调用 `keys()` 前就拦住 |
| 乙，scan 标成 late | `r["state"] == "ok"` | 按 ID 进入 scan 分支，实际状态为 late |
| 丙，sync 的状态写成原因 | `r["state"] == "late"` | 状态先失败，后面的详情检查没执行 |
| 丁，多一条 sync | `len(rows) == 2` | 实际有三条，还未进入循环 |

`<=` 在这里判断必需字段集合是否为字典键的子集，允许有额外字段。先检查键，再读 `r["id"]`，缺键就会在断言处停下。

**为什么同时检查长度和 ID？** 两条 `sync` 能通过长度检查，三条 `scan, sync, sync` 能通过集合检查。两项一起用，才保证本题两个 ID 各出现一次。

---

## 相关笔记

- [[Day0-异步编程自测|任务二 · 六题自测与订正]]
- [[Day0-编程基础速查|任务一 · 编程基础速查]]
