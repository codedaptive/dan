"""Wire the Codex queue contract to its adapter over an in-memory process runner, and to its fake."""

import pytest

from dan.adapters.codex_queue import CodexQueueAdapter
from dan.fakes.clock import FakeClock
from dan.fakes.codex_queue import FakeCodexQueue
from dan.fakes.proc import FakeProc
from dan.model.process import Result


@pytest.fixture(params=["adapter-default", "adapter-custom", "fake"])
def codex_queue(request):
    def build(success):
        if request.param == "fake":
            queue = FakeCodexQueue(result=success)
            return queue, queue.calls, lambda thread, text: (thread, text)
        proc = FakeProc(FakeClock())
        binary = "codex" if request.param == "adapter-default" else "custom-codex"
        calls = []

        def run(call):
            calls.append(call.argv)
            return 0, Result(0 if success else 1)

        proc.programs[binary] = run
        queue = CodexQueueAdapter(proc) if request.param == "adapter-default" else CodexQueueAdapter(proc, binary)
        return queue, calls, lambda thread, text: (binary, "queue", "--thread", thread, "--message", text)
    return build
