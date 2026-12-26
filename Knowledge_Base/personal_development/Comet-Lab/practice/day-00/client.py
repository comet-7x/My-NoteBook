import asyncio
from datetime import datetime

HOST = "127.0.0.1"
PORT = 8765


def log(message: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] {message}")


async def request(name: str, payload: str, delay: float = 0.0) -> str:
    """
    发起一次 TCP 请求。

    delay 用于模拟客户端在发送请求前等待。
    """
    log(f"{name} 开始")

    if delay:
        await asyncio.sleep(delay)

    reader, writer = await asyncio.open_connection(HOST, PORT)

    try:
        writer.write(payload.encode())
        await writer.drain()

        response = await asyncio.wait_for(reader.read(1024), timeout=3)
        response_text = response.decode().strip()

        log(f"{name} 收到响应：{response_text}")

        if response_text == "server error":
            raise ValueError(f"{name} 收到服务端错误")

        return response_text
    finally:
        writer.close()
        try:
            await writer.wait_closed()
        except Exception:
            pass


async def task_a():
    return await request("A", "ok", delay=0.0)


async def task_b():
    # 这个任务会运行很久，用于观察 gather 抛异常后是否继续
    return await request("B", "slow", delay=0.0)


async def task_c():
    # C 先失败
    return await request("C", "fail", delay=0.0)


async def task_d():
    # D 晚一点失败，用于观察它的异常是否还会从 gather 抛出
    return await request("D", "fail", delay=0.5)


async def watch_tasks(tasks: list[asyncio.Task]) -> None:
    """
    周期性打印任务状态。

    done() 为 True 表示任务已经结束，包括：
    - 正常返回
    - 抛出异常
    - 被取消
    """
    while True:
        await asyncio.sleep(0.2)

        states = []
        for index, task in enumerate(tasks, start=1):
            if task.done():
                if task.cancelled():
                    state = "cancelled"
                elif task.exception() is not None:
                    state = f"exception={task.exception()!r}"
                else:
                    state = f"result={task.result()!r}"
            else:
                state = "running"

            states.append(f"T{index}:{state}")

        log("状态 | " + " | ".join(states))


async def main():
    # 先创建任务，方便观察它们的生命周期
    tasks = [
        asyncio.create_task(task_a(), name="task-a"),
        asyncio.create_task(task_b(), name="task-b"),
        asyncio.create_task(task_c(), name="task-c"),
        asyncio.create_task(task_d(), name="task-d"),
    ]

    # 后台状态监控
    watcher = asyncio.create_task(watch_tasks(tasks), name="watcher")

    try:
        # 默认 return_exceptions=False
        # C 失败后，gather 会立即抛出 C 的异常
        await asyncio.gather(*tasks)
    except Exception as exc:
        log(f"gather 捕获到首个异常：{exc!r}")

        # 这里不主动取消 B、D，观察它们是否继续运行
        log("gather 已返回，等待 1.5 秒，观察 B、D 是否继续运行")
        await asyncio.sleep(1.5)

        log("准备退出 main，观察 asyncio.run 是否取消未完成任务")
        # 这里直接结束 main，不手动 cancel B、D
        return
    finally:
        # 监控任务也需要清理
        if not watcher.done():
            watcher.cancel()
            try:
                await watcher
            except asyncio.CancelledError:
                pass


if __name__ == "__main__":
    asyncio.run(main())
