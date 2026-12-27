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


rows = [
    {"id": "scan", "state": "ok", "detail": "success"},
    {"id": "sync", "state": "late", "detail": "超过 0.5 秒"},
]
required_fields = ["id", "state", "detail"]

for r in rows:
    assert isinstance(r, dict)
    keys = r.keys()
    assert all(field in keys for field in required_fields)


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
