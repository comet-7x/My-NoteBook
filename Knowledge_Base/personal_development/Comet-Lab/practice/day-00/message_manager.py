import uuid
from copy import deepcopy
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import Literal


class Role(StrEnum):
    ASSISTANT = "assistant"
    USER = "user"
    SYSTEM = "system"
    TOOL = "tool"


@dataclass
class SingleMessage:
    role: Role
    content: str

    message_id: str | None = None

    def __post_init__(self):
        if not isinstance(self.role, Role):
            self.role = Role(self.role)
        if not self.message_id:
            self.message_id = uuid.uuid4().hex


Messages = list[SingleMessage]


class SessionManager:
    def __init__(self):
        """
        Initialize the SessionManager.
        """
        self.sessions: dict[str, Messages] = {}

    def add_session_messages(
        self, session_id: str, messages: SingleMessage | Messages
    ) -> None:
        """
        Add messages to the session.
        """
        if session_id not in self.sessions:
            self.sessions[session_id] = []
        if isinstance(messages, SingleMessage):
            self.sessions[session_id].append(messages)
        else:
            self.sessions[session_id].extend(messages)

    def list_sessions(self) -> list[str]:
        """
        List all sessions.
        """
        return list(self.sessions.keys())

    def get_session(self, session_id: str) -> Messages:
        """
        Get a deep copy of the messages for a specific session ID.
        """
        if session_id not in self.sessions:
            return []
        session_messages = self.sessions.get(session_id, [])
        return deepcopy(session_messages)

    def clear_all_sessions(self) -> None:
        """
        Clear all sessions.
        """
        self.sessions.clear()

    def delete_session(self, session_id: str) -> None:
        """
        Delete all sessions for a specific session ID.
        """
        if session_id in self.sessions:
            del self.sessions[session_id]


class MessageManager:
    def __init__(self):
        self.session_manager = SessionManager()

    def add_messages(self, session_id: str, message: SingleMessage | Messages) -> None:
        add_messages = deepcopy(message)
        if isinstance(add_messages, dict):
            add_messages = SingleMessage(**add_messages)
        if isinstance(add_messages, list):
            add_messages = [
                SingleMessage(**m) if isinstance(m, dict) else m for m in add_messages
            ]
        self.session_manager.add_session_messages(session_id, add_messages)

    def get_messages(
        self,
        session_id: str,
        length: int | None = None,
        direction: Literal["last", "first"] = "last",
    ) -> Messages:
        messages = self.session_manager.get_session(session_id)
        max_length = len(messages)
        if length is None:
            return messages
        elif 0 < length <= max_length:
            if direction == "last":
                return messages[-length:]
            elif direction == "first":
                return messages[:length]
            else:
                raise ValueError(f"Invalid direction: {direction}")
        else:
            raise ValueError(f"Length out of range: {length}")

    def clear_all_messages(self, session_id: str) -> None:
        self.session_manager.delete_session(session_id)

    def clear_all_sessions(self) -> None:
        self.session_manager.clear_all_sessions()


class NewMessageManager:
    def __init__(self):
        self.sessions: dict[str, Messages] = {}

    def create_session(self, session_id: str) -> None:
        if session_id not in self.sessions:
            self.sessions[session_id] = []

    def add_messages(self, session_id: str, message: SingleMessage | Messages) -> None:
        copy_message = deepcopy(message)

        if isinstance(copy_message, dict):
            normalized_messages = [SingleMessage(**copy_message)]
        elif isinstance(copy_message, list):
            normalized_messages = [
                SingleMessage(**m) if isinstance(m, dict) else m for m in copy_message
            ]
        elif isinstance(copy_message, SingleMessage):
            normalized_messages = [copy_message]
        elif isinstance(copy_message, Messages):
            normalized_messages = copy_message

        # 判断会话是否存在需要放在消息标准化处理之后，防止在消息标准化过程中失败，导致创建空会话
        if session_id not in self.sessions:
            self.create_session(session_id)

        self.sessions[session_id].extend(normalized_messages)

    def delete_session(self, session_id: str) -> bool:
        if session_id in self.sessions:
            del self.sessions[session_id]
            return True
        return False

    def delete_messages(
        self,
        session_id: str,
        count: int | None = None,
        direction: Literal["last", "first"] = "last",
    ) -> int:
        if session_id not in self.sessions or count == 0:
            return 0
        if count is None:
            deleted_count = len(self.sessions[session_id])
            self.sessions[session_id].clear()
            return deleted_count
        elif 0 < count <= len(self.sessions[session_id]):
            if direction == "last":
                del self.sessions[session_id][-count:]
                return count
            elif direction == "first":
                del self.sessions[session_id][:count]
                return count
            else:
                raise ValueError(f"Invalid direction: {direction}")
        else:
            raise ValueError(f"Delete count out of range: {count}")

    def update_message(
        self, session_id: str, index: int, message: SingleMessage
    ) -> SingleMessage | None:
        if session_id not in self.sessions:
            return None
        if 0 <= index < len(self.sessions[session_id]):
            old_message = self.sessions[session_id][index]
            if old_message == message:
                return deepcopy(old_message)
            # 旧版做法
            # copy_message = deepcopy(message)
            # self.sessions[session_id][index] = copy_message
            # # 更新消息不可以改变已经产生的旧消息的message_id
            # # 当前做法是：先更新消息，再更新消息的message_id，目前没有找到更好的做法
            # self.sessions[session_id][index].message_id = old_message.message_id
            # return deepcopy(self.sessions[session_id][index])

            # 新版做法：利用魔术方法__dict__复制消息属性，再更新message_id，最后创建新的SingleMessage对象
            # attrs = deepcopy(message.__dict__)
            # attrs["message_id"] = old_message.message_id
            # new_message = SingleMessage(**attrs)
            # self.sessions[session_id][index] = new_message
            # return deepcopy(new_message)

            # GPT给的做法
            new_message = replace(message, message_id=old_message.message_id)
            self.sessions[session_id][index] = new_message
            return deepcopy(new_message)
        else:
            raise ValueError(f"Index out of range: {index}")

    def list_sessions(self) -> list[str]:
        return list(self.sessions.keys())

    def get_messages(
        self,
        session_id: str,
        count: int | None = None,
        direction: Literal["last", "first"] = "last",
    ) -> Messages:
        if session_id not in self.sessions:
            return []
        if count is None:
            return deepcopy(self.sessions[session_id])
        elif 0 < count <= len(self.sessions[session_id]):
            if direction == "last":
                return deepcopy(self.sessions[session_id][-count:])
            elif direction == "first":
                return deepcopy(self.sessions[session_id][:count])
            else:
                raise ValueError(f"Invalid direction: {direction}")
        else:
            raise ValueError(f"Get count out of range: {count}")


def example_usage_1(manager: MessageManager):
    input_messages = [
        SingleMessage(role=Role.USER, content="Hello third"),
        SingleMessage(role=Role.ASSISTANT, content="Hi third!"),
    ]
    manager.add_messages("session1", input_messages[0])
    manager.add_messages("session1", input_messages[1])
    print(manager.get_messages("session1"))
    manager.clear_all_messages("session1")
    print(manager.get_messages("session1"))


def example_usage_2(manager: MessageManager):
    input_messages = [
        SingleMessage(role=Role.USER, content="Hello third"),
        SingleMessage(role=Role.ASSISTANT, content="Hi third!"),
    ]
    manager.add_messages("session2", input_messages)
    print(manager.get_messages("session2"))
    manager.clear_all_messages("session2")
    print(manager.get_messages("session2"))


def example_usage_3(manager: MessageManager):
    input_messages = [
        {"role": Role.USER, "content": "Hello fourth"},
        {"role": Role.ASSISTANT, "content": "Hi fourth!"},
    ]
    manager.add_messages("session3", input_messages[0])
    manager.add_messages("session3", input_messages[1])
    print(manager.get_messages("session3"))
    manager.clear_all_messages("session3")
    print(manager.get_messages("session3"))


def example_usage_4(manager: MessageManager):
    input_messages = [
        {"role": Role.USER, "content": "Hello fifth"},
        {"role": Role.ASSISTANT, "content": "Hi fifth!"},
    ]
    manager.add_messages("session4", input_messages)
    output_messages = manager.get_messages("session4")
    output_messages.clear()
    print("output_messages:", output_messages)
    print("messages after clear:", manager.get_messages("session4"))


def example_usage_5(manager: MessageManager):
    input_messages = [
        {"role": Role.USER, "content": "Hello fifth"},
        {"role": Role.ASSISTANT, "content": "Hi fifth!"},
    ]
    manager.add_messages("session5", input_messages)
    output_messages = manager.get_messages("session5", 1)
    output_messages.clear()
    print("output_messages:", output_messages)
    print("messages after clear:", manager.get_messages("session5"))


def example_usage_6(manager: MessageManager):
    input_messages = [
        {"role": Role.USER, "content": "Hello sixth"},
        {"role": Role.ASSISTANT, "content": "Hi sixth!"},
    ]
    manager.add_messages("session6", input_messages)
    output_messages = manager.get_messages("session6", 1)
    print("output messages before modification:", output_messages)
    output_messages[0].content = "被外部修改了"
    print("messages after modification:", manager.get_messages("session6"))
    print("output messages:", output_messages)


def example_usage_7(manager: MessageManager):
    input_messages = [
        {"role": "assistant", "content": "Hi seventh!"},
        {"role": "unknown", "content": "Hello"},
    ]
    try:
        manager.add_messages("session7", input_messages)
    except ValueError as e:
        print("Error adding message:", e)


def example_usage_8(manager: MessageManager):
    message = SingleMessage(Role.USER, "Hello")
    print("messages in A before modification:", manager.get_messages("A"))
    print("messages in B before modification:", manager.get_messages("B"))

    manager.add_messages("A", message)
    manager.add_messages("B", message)

    message.content = "从外部修改了"
    print("messages in A after modification:", manager.get_messages("A"))
    print("messages in B after modification:", manager.get_messages("B"))


def example_usage_9(manager: MessageManager):
    input_messages = [
        {"role": Role.USER, "content": "Hello ninth"},
        {"role": Role.ASSISTANT},
    ]
    try:
        manager.add_messages("session9", input_messages)
    except TypeError as e:
        print("Error adding message:", e)


def example_usage_10(manager: NewMessageManager):
    input_messages = [
        {"role": Role.USER, "content": "Hello tenth"},
        {"role": Role.ASSISTANT, "content": "Hi tenth!"},
    ]
    manager.add_messages("session10", input_messages)
    old_messages = manager.get_messages("session10")
    print("messages before deletion:", old_messages)
    delete_count = manager.delete_messages("session10", 0)
    assert delete_count == 0
    print("deleted messages count:", delete_count)
    new_messages = manager.get_messages("session10")
    print("messages after deletion:", new_messages)
    assert old_messages == new_messages

    assert len(manager.get_messages("session10")) == 2


def example_usage_11(manager: NewMessageManager):
    input_messages = [
        {"role": Role.USER, "content": "Hello eleventh"},
        {"role": Role.ASSISTANT, "content": "Hi eleventh!"},
    ]
    manager.add_messages("session11", input_messages)
    message = manager.get_messages("session11", 1)[0]
    print("message before update:", message)
    result = manager.update_message("session11", 0, message)

    result.content = "被外部修改了"

    print("message after update:", result)

    print(manager.get_messages("session11", 1))


if __name__ == "__main__":
    manager = MessageManager()
    new_manager = NewMessageManager()

    print("Running example usage 1")
    example_usage_1(manager)
    print("Running example usage 2")
    example_usage_2(manager)
    print("Running example usage 3")
    example_usage_3(manager)
    print("Running example usage 4")
    example_usage_4(manager)
    print("Running example usage 5")
    example_usage_5(manager)
    print("Running example usage 6")
    example_usage_6(manager)
    print("Running example usage 7")
    example_usage_7(manager)
    print("Running example usage 8")
    example_usage_8(manager)
    print("Running example usage 9")
    example_usage_9(manager)
    print("Running example usage 10")
    example_usage_10(new_manager)
    print("Running example usage 11")
    example_usage_11(new_manager)
