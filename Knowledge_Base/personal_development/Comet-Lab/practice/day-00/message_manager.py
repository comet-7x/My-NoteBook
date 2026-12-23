

class MessageManager:
    def __init__(self):
        """
        Initialize the MessageManager.
        """
        self.messages: dict[str, list] = {}

    def add_message(self, session_id, message) -> None:
        """
        Add a message to the list.
        """
        if session_id not in self.messages:
            self.messages[session_id] = []
        self.messages[session_id].append(message)

    def list_messages(self) -> dict[str, list]:
        """
        List all messages.
        """
        # Implementation for listing messages
        for session_id, messages in self.messages.items():
            print(f"Messages for ID {session_id}:")
            for msg in messages:
                print(f"- {msg}")
        return self.messages

    def get_messages(self, session_id) -> list:
        """
        Get messages for a specific session ID.
        """
        if session_id not in self.messages:
            return []
        return self.messages.get(session_id, [])

    def clear_all_messages(self) -> None:
        """
        Clear all messages.
        """
        self.messages.clear()

    def delete_messages(self, session_id) -> None:
        """
        Delete all messages for a specific session ID.
        """
        if session_id in self.messages:
            del self.messages[session_id]
