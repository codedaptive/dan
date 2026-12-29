# codechi:test zit
"""Queued message delivery on the Codex queue adapter and its fake."""
import pytest


@pytest.mark.parametrize("thread,text,success", [
    ("thread-123", "Hello from Dan", True),
    ("thread with spaces", "line one\n--message $HOME; line two", True),
    ("thread-123", "Retry this message", False),
])
def test_codex_queue_deliver(codex_queue, thread, text, success):
    queue, calls, expected_call = codex_queue(success)
    assert queue.deliver(thread, text) is success
    assert calls == [expected_call(thread, text)]
