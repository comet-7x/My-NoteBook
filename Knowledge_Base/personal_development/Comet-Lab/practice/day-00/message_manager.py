from dataclasses import dataclass
from enum import StrEnum


class MessageRole(StrEnum):
    Assistant = "assistant"
    User = "user"
    System = "system"
    Tool = "tool"


@dataclass
class SingleMessage:
    role: MessageRole
    content: str


Messages = list[SingleMessage]


class SessionManager:
    def __init__(self):
        """
        Initialize the SessionManager.
        """
        self.sessions: dict[str, Messages] = {}

    def add_session_message(self, session_id: str, messages: SingleMessage | Messages) -> None:
        """
        Add a message to the session.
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

    def get_session(self, session_id: str) -> Message:
        """
        Get sessions for a specific session ID.
        """
        if session_id not in self.sessions:
            return []
        return self.sessions.get(session_id, [])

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

    def add_message(self, session_id: str, message: Message) -> None:
        self.session_manager.add_session_message(session_id, message)

    def get_messages(self, session_id: str, length: int = 0) -> Message:
        messages = self.session_manager.get_session(session_id)
        if length > 0:
            return messages[-length:]
        return messages

    def clear_all_messages(self, session_id: str) -> None:
        self.session_manager.delete_session(session_id)

    def clear_all_sessions(self) -> None:
        self.session_manager.clear_all_sessions()


if __name__ == "__main__":
    manager = MessageManager()
    sessions = {
        "session1": [{MessageRole.User: "Hello"}, {MessageRole.Assistant: "Hi there!"}],
        "session2": [
            {MessageRole.User: "Hello again"},
            {MessageRole.Assistant: "Hi again!"},
        ],
    }
    manager.add_message("session1", sessions["session1"])
    manager.add_message("session2", sessions["session2"])
    print("get all messages")
    print(manager.get_messages("session1"))
    print(manager.get_messages("session2"))

    print("get last 1 message from session1")
    print(manager.get_messages("session1", 1))
