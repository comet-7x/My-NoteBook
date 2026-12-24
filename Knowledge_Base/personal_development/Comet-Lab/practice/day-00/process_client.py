import asyncio
import time


async def process_llm_client(request: str, limit: asyncio.Semaphore | None = None):
    async def run():
        await asyncio.sleep(0.3)
        runtime = time.perf_counter() - start_time
        print(
            f"Processed request '{request}' in {runtime:.2f} seconds, start_time={start_time}, end_time={time.perf_counter()}"
        )
        return f"reply-{request}"

    if limit is not None:
        async with limit:
            start_time = time.perf_counter()
            return await run()
    else:
        start_time = time.perf_counter()
        return await run()


async def recieve_input_request(request: list[str]):
    pass


async def example_1():
    start_time = time.perf_counter()
    request = ["A", "B", "C", "D", "E"]
    task = [process_llm_client(r) for r in request]
    # asyncio.gather会自动将传入的协程列表转换为任务并并发执行，返回每个任务的结果列表
    result = await asyncio.gather(*task)
    runtime = time.perf_counter() - start_time
    print(f"Example 1 started at {start_time}, runtime={runtime:.2f} seconds")
    return result


async def example_2(llm_client_limit: int = 2):
    llm_client_limit = asyncio.Semaphore(llm_client_limit)
    start_time = time.perf_counter()
    request = ["F", "G", "H", "I", "J"]
    task = [asyncio.create_task(process_llm_client(r)) for r in request]
    async with llm_client_limit:
        result = await asyncio.gather(*task)
    runtime = time.perf_counter() - start_time
    print(f"Example 2 started at {start_time}, runtime={runtime:.2f} seconds")
    return result


async def example_3(llm_client_limit: int = 2):
    llm_client_limit = asyncio.Semaphore(llm_client_limit)
    start_time = time.perf_counter()
    request = ["F", "G", "H", "I", "J"]
    task = [
        asyncio.create_task(process_llm_client(r, llm_client_limit)) for r in request
    ]
    result = await asyncio.gather(*task)
    runtime = time.perf_counter() - start_time
    print(f"Example 3 started at {start_time}, runtime={runtime:.2f} seconds")
    return result


if __name__ == "__main__":
    # a = asyncio.run(example_1())
    # print(a)
    # b = asyncio.run(example_2(2))
    # print(b)
    c = asyncio.run(example_3(2))
    print(c)
