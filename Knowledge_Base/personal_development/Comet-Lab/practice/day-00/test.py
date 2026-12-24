from dataclasses import dataclass
from enum import StrEnum


class Role(StrEnum):
    USER = "user"


@dataclass
class Message:
    role: Role
    content: str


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
