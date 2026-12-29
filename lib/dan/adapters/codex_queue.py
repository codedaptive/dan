from dan.model.errors import ProcessError
from dan.ports.codex_queue import CodexQueue
from dan.ports.proc import Proc


class CodexQueueAdapter(CodexQueue):
    def __init__(self, proc: Proc, binary: str = "codex"):
        self._proc = proc
        self._binary = binary

    def deliver(self, thread: str, text: str) -> bool:
        try:
            result = self._proc.run([self._binary, "queue", "--thread", thread, "--message", text], timeout=30)
        except ProcessError:
            return False
        return result.returncode == 0
