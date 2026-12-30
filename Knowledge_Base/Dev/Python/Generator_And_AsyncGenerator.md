---
title: Generator_And_AsyncGenerator
date: 2026-02-09
tags: [Dev, Python]
aliases: []
---

# Python 生成器（Generator）与异步生成器（AsyncGenerator）实战笔记

## 一、核心知识点总结

### 1. 生成器类型注解规则

| 类型注解             | 格式                                           | 参数含义                         | 核心差异              |
| ---------------- | -------------------------------------------- | ---------------------------- | ----------------- |
| `Generator`      | `Generator[YieldType, SendType, ReturnType]` | ① 产出值类型<br>② 接收值类型 ③ 最终返回值类型 | 支持定义最终 return 值类型 |
| `AsyncGenerator` | `AsyncGenerator[YieldType, SendType]`        | ① 产出值类型 ② 接收值类型              | 无返回值类型（PEP 规范省略）  |

- **YieldType**：生成器通过 `yield` 产出的值的类型（外部遍历获取的结果类型）；
- **SendType**：生成器通过 `gen.send(xxx)`/`agen.asend(xxx)` 接收的输入值类型（`None` 表示不接收输入）；
- **ReturnType**：仅普通生成器有，标记生成器结束时 `return` 的值类型（实际极少使用）。

### 2. 生成器函数的关键特性

- 函数体内只要包含 `yield`，调用后**必返回生成器对象**，而非 `return` 语句的值；
- 普通生成器函数的 `return` 值会被包装在 `StopIteration` 异常的 `value` 属性中，无法直接获取；
- 实现 “分支返回普通对象 / 生成器”：需将 `yield` 逻辑抽离到**内部生成器函数**，主函数仅返回普通对象或生成器对象。

### 3. 同步 / 异步生成器使用差异

|维度|同步生成器|异步生成器|
|---|---|---|
|定义方式|普通函数 + `yield`|`async def` 函数 + `yield`|
|遍历方式|普通 `for` 循环|`async for` 循环|
|休眠 / IO 模拟|`time.sleep()`|`asyncio.sleep()`|
|启动 / 发送值|`next(gen)`/`gen.send()`|`agen.asend(None)`|
|运行方式|直接调用|需通过 `asyncio.run()` 运行|

## 二、完整可运行代码

```python
from typing import Generator, AsyncGenerator
import asyncio
from time import sleep


# 基础响应类定义
class ChatAgentResponse:
    """普通聊天响应类（非流式）"""
    def __init__(self, content: str):
        self.content = content


class StreamingChatAgentResponse:
    """流式聊天响应类（逐个返回片段）"""
    def __init__(self, chunk: str):
        self.chunk = chunk


# 同步 ChatAgent 实现
class ChatAgent:
    def run(
        self,
        message: str,
        stream: bool = False,
    ) -> ChatAgentResponse | Generator[StreamingChatAgentResponse, None, None]:
        """
        同步运行聊天代理

        Args:
            message: 用户输入消息
            stream: 是否开启流式返回

        Returns:
            非流式：ChatAgentResponse 对象；流式：生成器对象
        """
        if not stream:
            # 非流式：直接返回普通响应对象
            return ChatAgentResponse(f"收到你的同步非流式消息：{message}")
        else:
            # 流式：返回内部生成器函数的执行结果（生成器对象）
            def stream_generator():
                for chunk in ["同", "步", "流", "式"]:
                    sleep(0.5)  # 模拟同步IO等待
                    yield StreamingChatAgentResponse(chunk)
            return stream_generator()


# 异步 ChatAgent 实现
class AsyncChatAgent:
    async def run(
        self,
        message: str,
        stream: bool = False,
    ) -> ChatAgentResponse | AsyncGenerator[StreamingChatAgentResponse, None]:
        """
        异步运行聊天代理
        
        Args:
            message: 用户输入消息
            stream: 是否开启流式返回

        Returns:
            非流式：ChatAgentResponse 对象；流式：异步生成器对象
        """
        if not stream:
            # 非流式：直接返回普通响应对象
            return ChatAgentResponse(f"收到你的异步非流式消息：{message}")
        else:
            # 流式：返回内部异步生成器函数的执行结果（异步生成器对象）
            async def stream_generator():
                for chunk in ["异", "步", "流", "式"]:
                    await asyncio.sleep(0.5)  # 模拟异步IO等待
                    yield StreamingChatAgentResponse(chunk)
            return stream_generator()


# 同步测试函数
def test_non_streaming_agent():
    """测试同步非流式响应"""
    agent = ChatAgent()
    normal_res = agent.run("测试同步非流式", stream=False)
    print("=== 同步非流式测试结果 ===")
    if isinstance(normal_res, ChatAgentResponse):
        print(normal_res.content)
    print("\n")


def test_streaming_agent():
    """测试同步流式响应"""
    agent = ChatAgent()
    stream_gen = agent.run("测试同步流式", stream=True)
    print("=== 同步流式测试结果 ===")
    if not isinstance(stream_gen, ChatAgentResponse):
        for res in stream_gen:
            print(res.chunk, end="", flush=True)
    print("\n\n")


# 异步测试函数
async def test_async_non_streaming_agent():
    """测试异步非流式响应"""
    agent = AsyncChatAgent()
    normal_res = await agent.run("测试异步非流式", stream=False)
    print("=== 异步非流式测试结果 ===")
    if isinstance(normal_res, ChatAgentResponse):
        print(normal_res.content)
    print("\n")


async def test_async_streaming_agent():
    """测试异步流式响应"""
    agent = AsyncChatAgent()
    stream_gen = await agent.run("测试异步流式", stream=True)  # 异步生成器无需 await
    print("=== 异步流式测试结果 ===")
    if not isinstance(stream_gen, ChatAgentResponse):
        async for res in stream_gen:
            print(res.chunk, end="", flush=True)
    print("\n")


# 主函数：按需执行测试
if __name__ == "__main__":
    # 运行同步测试
    # test_non_streaming_agent()
    # test_streaming_agent()

    # 运行异步测试
    asyncio.run(test_async_non_streaming_agent())
    asyncio.run(test_async_streaming_agent())
```

## 三、关键注意事项

1. 异步生成器调用时**无需提前 await**（`stream_gen = agent.run(...)`），仅在 `async for` 遍历时处理异步逻辑；
2. 若需让异步生成器接收外部输入，需将 `SendType` 从 `None` 改为对应类型（如 `str`），并通过 `agen.asend(xxx)` 发送值；
3. 实际业务中，`sleep`/`asyncio.sleep` 可替换为真实的 LLM 接口调用、数据库查询等 IO 操作。

## 四、闭包函数的必要性（核心疑问解答）

### 1. 核心原因：Python 生成器函数的判定规则

Python 判定 “函数是否为生成器函数” 的规则：

> **只要函数体包含 `yield` 关键字（无论是否执行到），该函数就会被标记为生成器函数，调用后必返回生成器对象**。

若直接在 `run` 方法中写 `yield`（不使用闭包），即使 `yield` 仅在 `stream=True` 分支，`run` 也会被判定为生成器函数：

- 调用 `run(..., stream=False)` 时，返回的是**空生成器对象**（而非预期的 `ChatAgentResponse`）；
- `return` 的值会被包装在 `StopIteration` 异常中，需捕获异常才能获取，完全违背 “非流式直接返回普通对象” 的需求。

### 2. 反面例子（不使用闭包的问题）

```python
# 反面例子：直接在 run 中写 yield，导致非流式返回异常
class BadChatAgent:
    def run(
        self,
        message: str,
        stream: bool = False,
    ) -> ChatAgentResponse | Generator[StreamingChatAgentResponse, None, None]:
        if not stream:
            return ChatAgentResponse(f"同步非流式：{message}")  # 无法直接返回
        else:
            for chunk in ["同", "步", "流", "式"]:
                sleep(0.5)
                yield StreamingChatAgentResponse(chunk)

# 测试：非流式调用返回生成器，而非普通对象
bad_agent = BadChatAgent()
res = bad_agent.run("测试", stream=False)
print(type(res))  # 输出：<class 'generator'>（预期是 ChatAgentResponse）
# 需捕获异常才能拿到 return 的值（反直觉）
try:
    next(res)
except StopIteration as e:
    print(e.value.content)  # 才能拿到 "同步非流式：测试"
```

### 3. 闭包的核心作用

- **隔离生成器判定**：闭包（内部函数）封装 `yield` 逻辑，主函数 `run` 无 `yield`，因此是普通函数，可正常返回 `ChatAgentResponse`；
- **自动捕获变量**：闭包可直接使用外部 `run` 方法的 `message`、`self` 等变量，无需手动传参，代码更简洁；
- **逻辑内聚**：流式逻辑和 `run` 方法的分支逻辑紧耦合，可读性更高。

### 4. 替代方案（非闭包实现）

闭包不是唯一方案，也可将流式逻辑写成类的独立方法，但代码更繁琐：

```python
# 替代方案：独立方法（无闭包）
class ChatAgent:
    def run(
        self,
        message: str,
        stream: bool = False,
    ) -> ChatAgentResponse | Generator[StreamingChatAgentResponse, None, None]:
        if not stream:
            return ChatAgentResponse(f"同步非流式：{message}")
        else:
            return self._stream_generator(message)  # 调用独立方法
    
    # 独立生成器方法（需手动传参）
    def _stream_generator(self, message: str):
        for chunk in ["同", "步", "流", "式"]:
            sleep(0.5)
            yield StreamingChatAgentResponse(chunk)
```


## 五、总结

1. `Generator` 有 3 个类型参数（产出 / 接收 / 返回值），`AsyncGenerator` 仅 2 个（产出 / 接收值），核心差异是异步生成器省略了返回值类型；
2. 生成器函数只要含 `yield` 就返回生成器对象，需通过内部闭包函数抽离逻辑，实现 “普通对象 / 生成器” 分支返回；
3. 同步 / 异步生成器的核心差异在定义（`async def`）、遍历（`async for`）和运行方式（`asyncio.run`），核心的产出 / 接收值逻辑一致；
4. 闭包的核心作用是隔离生成器判定，让主函数保持 “普通函数” 身份，是实现分支返回的最优工程方案（替代方案更繁琐）。

---

## 相关笔记

**内部函数何时读取外层变量**

- [[从切片预览理解闭包晚绑定|用四个预览按钮观察闭包的晚绑定]]
