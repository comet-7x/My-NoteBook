import asyncio
import time


async def process_llm_client(
    request: str,
    limit: asyncio.Semaphore | None = None,
    batch_start: float | None = None,
):
    async def run():
        start_time = time.perf_counter()
        await asyncio.sleep(0.3)
        end_time = time.perf_counter()
        runtime = end_time - start_time
        relative_start = (
            f"{(start_time - batch_start):.3f}" if batch_start is not None else "N/A"
        )
        relative_end = (
            f"{(end_time - batch_start):.3f}" if batch_start is not None else "N/A"
        )
        print(
            f"request:{request} relative_start={relative_start},"
            f"relative_end={relative_end}",
            f"runtime={runtime:.3f}",
        )
        return f"reply-{request}"

    if limit is not None:
        async with limit:
            return await run()
    else:
        return await run()


async def process_llm_client_1(
    request: str,
    limit: asyncio.Semaphore | None = None,
    batch_start: float | None = None,
):
    async def run():
        start_time = time.perf_counter()
        if request == "A":
            await asyncio.sleep(0.4)
        elif request == "B":
            await asyncio.sleep(2.0)
        elif request == "D":
            await asyncio.sleep(0.9)
        elif request == "E":
            await asyncio.sleep(0.2)
        end_time = time.perf_counter()
        runtime = end_time - start_time
        relative_start = (
            f"{(start_time - batch_start):.3f}" if batch_start is not None else "N/A"
        )
        relative_end = (
            f"{(end_time - batch_start):.3f}" if batch_start is not None else "N/A"
        )
        print(
            f"request:{request} relative_start={relative_start},"
            f"relative_end={relative_end}",
            f"runtime={runtime:.3f}",
        )
        return f"reply-{request}"

    if limit is not None:
        async with limit:
            if request == "A" or request == "B":
                try:
                    return await asyncio.wait_for(run(), timeout=1.0)
                except TimeoutError:
                    print(f"Timeout occurred for request {request}")
                    return None
            elif request == "D":
                try:
                    return await asyncio.wait_for(run(), timeout=1.5)
                except TimeoutError:
                    print(f"Timeout occurred for request {request}")
                    return None
            elif request == "E":
                try:
                    return await asyncio.wait_for(run(), timeout=0.7)
                except TimeoutError:
                    print(f"Timeout occurred for request {request}")
                    return None
    else:
        return await run()


async def process_llm_client_2(
    request: str,
    limit: asyncio.Semaphore | None = None,
    batch_start: float | None = None,
):
    async def run():
        if request == "A":
            await asyncio.sleep(0.4)
        elif request == "B":
            await asyncio.sleep(2.0)
        elif request == "D":
            await asyncio.sleep(0.9)
        elif request == "E":
            await asyncio.sleep(0.2)
        return f"reply-{request}"

    async def execute_run():
        if request == "A" or request == "B":
            timeout = 1.0
        elif request == "D":
            timeout = 1.5
        elif request == "E":
            timeout = 0.7
        else:
            timeout = None
        if limit is not None:
            async with limit:
                try:
                    start_time = time.perf_counter()
                    relative_start = (
                        (start_time - batch_start) if batch_start is not None else None
                    )
                    result = await asyncio.wait_for(run(), timeout=timeout)
                    status = "success"
                except TimeoutError:
                    result = f"Request {request} timed out after {timeout} seconds"
                    status = "timeout"
                finally:
                    end_time = time.perf_counter()
                    relative_end = (
                        (end_time - batch_start) if batch_start is not None else None
                    )
                    print(
                        f"Request {request} started at {relative_start}, ended at {relative_end}"
                    )
                return {
                    "request": request,
                    "relative_start": relative_start,
                    "relative_end": relative_end,
                    "runtime": end_time - start_time,
                    "status": status,
                    "result": result,
                }

        else:
            try:
                start_time = time.perf_counter()
                relative_start = (
                    (start_time - batch_start) if batch_start is not None else None
                )
                result = await asyncio.wait_for(run(), timeout=timeout)
                status = "success"
            except TimeoutError:
                result = f"Request {request} timed out after {timeout} seconds"
                status = "timeout"
            finally:
                end_time = time.perf_counter()
                relative_end = (
                    (end_time - batch_start) if batch_start is not None else None
                )
                print(
                    f"Request {request} started at {relative_start}, ended at {relative_end}"
                )
            return {
                "request": request,
                "relative_start": relative_start,
                "relative_end": relative_end,
                "runtime": end_time - start_time,
                "status": status,
                "result": result,
            }

    return await execute_run()


async def example_1():
    start_time = time.perf_counter()
    request = ["A", "B", "C", "D", "E"]
    task = [process_llm_client(r) for r in request]
    # asyncio.gather会自动将传入的协程列表转换为任务并并发执行，返回每个任务的结果列表
    result = await asyncio.gather(*task)
    end_time = time.perf_counter()
    runtime = end_time - start_time
    print(f"Example 1 started at {start_time}, runtime={runtime:.2f} seconds")
    return result


async def example_2(llm_client_limit: int = 2):
    llm_client_limit = asyncio.Semaphore(llm_client_limit)
    start_time = time.perf_counter()
    request = ["F", "G", "H", "I", "J"]
    task = [asyncio.create_task(process_llm_client(r)) for r in request]
    async with llm_client_limit:
        result = await asyncio.gather(*task)
    end_time = time.perf_counter()
    runtime = end_time - start_time
    print(f"Example 2 started at {start_time}, runtime={runtime:.2f} seconds")
    return result


async def example_3(llm_client_limit: int = 2):
    llm_client_limit = asyncio.Semaphore(llm_client_limit)
    batch_start = time.perf_counter()
    request = ["F", "G", "H", "I", "J"]
    task = [
        asyncio.create_task(process_llm_client(r, llm_client_limit, batch_start))
        for r in request
    ]
    result = await asyncio.gather(*task)
    batch_end = time.perf_counter()
    batch_runtime = batch_end - batch_start
    print(f"Example 3 started at {batch_start}, runtime={batch_runtime:.2f} seconds")
    return result


async def example_4(llm_client_limit: int = 2):
    llm_client_limit = asyncio.Semaphore(llm_client_limit)
    batch_start = time.perf_counter()
    request = ["A", "B", "D", "E"]
    task = [
        process_llm_client_1(request[0], llm_client_limit, batch_start),
        process_llm_client_1(request[1], llm_client_limit, batch_start),
        process_llm_client_1(request[2], llm_client_limit, batch_start),
        process_llm_client_1(request[3], llm_client_limit, batch_start),
    ]
    result = await asyncio.gather(*task)
    batch_end = time.perf_counter()
    batch_runtime = batch_end - batch_start
    print(f"Example 4 started at {batch_start}, runtime={batch_runtime:.2f} seconds")
    return result


async def example_5(llm_client_limit: int = 2):
    llm_client_limit = asyncio.Semaphore(llm_client_limit)
    batch_start = time.perf_counter()
    request = ["A", "B", "D", "E"]
    task = [
        process_llm_client_2(request[0], llm_client_limit, batch_start),
        process_llm_client_2(request[1], llm_client_limit, batch_start),
        process_llm_client_2(request[2], llm_client_limit, batch_start),
        process_llm_client_2(request[3], llm_client_limit, batch_start),
    ]
    result = await asyncio.gather(*task)
    batch_end = time.perf_counter()
    batch_runtime = batch_end - batch_start
    print(f"Example 5 started at {batch_start}, runtime={batch_runtime:.2f} seconds")
    return result


if __name__ == "__main__":
    # a = asyncio.run(example_1())
    # print(a)
    # b = asyncio.run(example_2(2))
    # print(b)
    # c = asyncio.run(example_3(2))
    # print(c)
    # d = asyncio.run(example_4(2))
    # print(d)
    e = asyncio.run(example_5(2))
    print(e)
