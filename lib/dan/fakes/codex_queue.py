from dan.ports.codex_queue import CodexQueue


class FakeCodexQueue(CodexQueue):
    def __init__(self, *, result: bool = True):
        self.result = result
        self.calls: list[tuple[str, str]] = []

    def deliver(self, thread: str, text: str) -> bool:
        self.calls.append((thread, text))
        return self.result
