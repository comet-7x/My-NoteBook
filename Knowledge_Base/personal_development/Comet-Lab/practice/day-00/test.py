from dataclasses import dataclass
from enum import StrEnum


class Role(StrEnum):
    USER = "user"


@dataclass
class Message:
    role: Role
    content: str


def recent(xs: list, count: int):
    if count < 0 or count > len(xs):
        raise ValueError("count out of range")

    return xs[-count:] if count > 0 else []


import asyncio
import time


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
        status = "failed"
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


if __name__ == "__main__":
    try:
        a = Message(Role.USER, "Hi")
        print(a)
    except Exception as e:
        print("Error creating message:", e)
    try:
        b = Message(Role.USER.value, 7)
        print(b)
    except Exception as e:
        print("Error creating message:", e)
    try:
        c = Message("guest", "Hi")
        print(c)
    except Exception as e:
        print("Error creating message:", e)

    from copy import deepcopy

    a = [{"n": 1}]
    b = a
    c = a.copy()
    d = deepcopy(a)
    print(a is b, a is c, a[0] is c[0], a == d, a[0] is d[0])

    c[0]["n"] = 2
    b.clear()
    print(a, b, c, d)
