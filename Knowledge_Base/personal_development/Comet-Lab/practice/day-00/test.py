from dataclasses import dataclass
from enum import StrEnum


class Role(StrEnum):
    USER = "user"


@dataclass
class Message:
    role: Role
    content: str

if __name__ == "__main__":