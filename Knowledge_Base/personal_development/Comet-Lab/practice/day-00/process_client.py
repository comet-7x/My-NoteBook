import asyncio
import time

llm_client_limit = asyncio.Semaphore(2)


async def process_llm_client(request: str, limit: asyncio.Semaphore = None):
    start_time = time.time()

    if limit is not None:
        async with limit:
            await asyncio.sleep(0.3)
            runtime = time.time() - start_time
            print(
                f"Processed request '{request}' in {runtime:.2f} seconds, start_time={start_time}, end_time={time.time()}"
            )
            return f"reply-{request}"
    else:
        await asyncio.sleep(0.3)
        runtime = time.time() - start_time
        print(
            f"Processed request '{request}' in {runtime:.2f} seconds, start_time={start_time}, end_time={time.time()}"
        )
        return f"reply-{request}"


async def recieve_input_request(request: list[str]):
    async with llm_client_limit:
        await asyncio.gather(
            asyncio.wait_for(process_llm_client(r), timeout=1) for r in request
        )


async def example_1():
    start_time = time.time()
    request = ["A", "B", "C", "D", "E"]
    task = [process_llm_client(r) for r in request]
    # asyncio.gather会自动将传入的协程列表转换为任务并并发执行，返回每个任务的结果列表
    result = await asyncio.gather(*task)
    runtime = time.time() - start_time
    print(f"Example 1 started at {start_time}, runtime={runtime:.2f} seconds")
    return result


async def example_2():
    start_time = time.time()
    request = ["F", "G", "H", "I", "J"]
    task = [asyncio.create_task(process_llm_client(r)) for r in request]
    async with llm_client_limit:
        result = await asyncio.gather(*task)
    runtime = time.time() - start_time
    print(f"Example 2 started at {start_time}, runtime={runtime:.2f} seconds")
    return result


async def example_3():
    start_time = time.time()
    request = ["F", "G", "H", "I", "J"]
    task = [
        asyncio.create_task(process_llm_client(r, llm_client_limit)) for r in request
    ]
    async with llm_client_limit:
        result = await asyncio.gather(*task)
    runtime = time.time() - start_time
    print(f"Example 3 started at {start_time}, runtime={runtime:.2f} seconds")
    return result


if __name__ == "__main__":
    # a = asyncio.run(example_1())
    # print(a)
    # b = asyncio.run(example_2())
    # print(b)
    c = asyncio.run(example_3())
    print(c)
