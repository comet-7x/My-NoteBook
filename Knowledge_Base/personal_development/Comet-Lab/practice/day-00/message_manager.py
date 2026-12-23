class MessageManager:
    def __init__(self):
        """
        Initialize the MessageManager.
        """
        self.messages: dict[str, list] = {}

    def add_message(self, message_id, message):
        """
        Add a message to the list.
        """
        if message_id not in self.messages:
            self.messages[message_id] = []
        self.messages[message_id].append(message)

    def list_messages(self):
        """
        List all messages.
        """
        # Implementation for listing messages
        for message_id, messages in self.messages.items():
            print(f"Messages for ID {message_id}:")
            for msg in messages:
                print(f"- {msg}")

    def clear_messages(self):
        """
        Clear all messages.
        """
        # Implementation for clearing messages
