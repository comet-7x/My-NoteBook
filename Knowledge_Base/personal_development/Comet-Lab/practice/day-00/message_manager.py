from enum import StrEnum


class MessageRole(StrEnum):
    Assistant = "assistant"
    User = "user"
    System = "system"
    Tool = "tool"




Message = list[dict[MessageRole, str]]


class SessionManager:
    def __init__(self):
        """
        Initialize the SessionManager.
        """
        self.sessions: dict[str, Message] = {}

    def add_message(self, session_id, message) -> None:
        """
        Add a message to the session.
        """
        if session_id not in self.sessions:
            self.sessions[session_id] = Message()
        self.sessions[session_id].append(message)

    def list_sessions(self) -> dict[str]:
        """
        List all sessions.
        """
        return list(self.sessions.keys())

    def get_session(self, session_id) -> Message:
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

    def delete_session(self, session_id) -> None:
        """
        Delete all sessions for a specific session ID.
        """
        if session_id in self.sessions:
            del self.sessions[session_id]


class MessageManager:
    def __init__(self):
        self.session_manager = SessionManager()
