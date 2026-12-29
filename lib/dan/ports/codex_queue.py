from typing import Protocol


class CodexQueue(Protocol):
    def deliver(self, thread: str, text: str) -> bool:
        """Queue one message for the thread and say whether Codex took it."""
        ...
