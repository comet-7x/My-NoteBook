import asyncio

llm_client_limit = asyncio.Semaphore(2)


async def process_llm_client(request: str):
    await asyncio.sleep(0.1)
    return f"reply-{request}"


async def recieve_input_request(request: list[str]):
    async with llm_client_limit:
        await asyncio.gather(
            asyncio.wait_for(process_llm_client(r), timeout=1) for r in request
        )


async def example_1():
    request = ["A", "B", "C", "D", "E"]
    task = [process_llm_client(r) for r in request]
    return await asyncio.gather(*task)


if __name__ == "__main__":
    a = asyncio.run(example_1())
    print(a)
