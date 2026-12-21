# codechi:test rit
"""Background task tracking over transcript records."""
import pytest
from dan.scheduler.background_tasks import background_tasks
from dan.testing import scheduler as loop

from loop_support import (
    BG_BLOB_CALL,
    BG_BLOB_ERROR,
    BG_CALL,
    BG_ERROR,
    BG_NOTIFICATION,
    BG_STARTED,
)


MOVED_CALL = (b'{"type":"assistant","timestamp":"2026-12-02T14:46:51.668Z",'
              b'"message":{"content":[{"type":"tool_use",'
              b'"id":"toolu_01XYN4DX2qMzXJ3yUvuGH1zj","name":"Bash",'
              b'"input":{"command":"run tests","description":"","timeout":3000000}}]}}')
MOVED_RESULT = (b'{"type":"user","timestamp":"2026-12-02T15:36:51.668Z",'
                b'"message":{"content":[{"type":"tool_result",'
                b'"tool_use_id":"toolu_01XYN4DX2qMzXJ3yUvuGH1zj",'
                b'"content":"Command did not complete within its 3000s timeout and was moved to the background '
                b'(ID: bjkxiqkkt). Output is being written to: /tmp/output"}]},'
                b'"toolUseResult":{"stdout":"","stderr":"","interrupted":false,"isImage":false,'
                b'"noOutputExpected":false,"backgroundTaskId":"bjkxiqkkt","timedOutAfterMs":3000000}}')


@pytest.mark.parametrize("lines, expected", [
    pytest.param((BG_CALL, BG_ERROR, BG_BLOB_CALL, BG_BLOB_ERROR), [], id="compact-error"),
    pytest.param((BG_CALL, BG_ERROR.replace(b'"is_error":true', b'"is_error": true'), BG_BLOB_CALL,
                  BG_BLOB_ERROR.replace(b'"is_error":true', b'"is_error": true')), [], id="spaced-error"),
    pytest.param((BG_CALL, BG_STARTED), ["Preflight flagged-lane filter"], id="ordinary-result"),
    pytest.param((BG_CALL, BG_STARTED, BG_NOTIFICATION), [], id="notification"),
    pytest.param((MOVED_CALL, MOVED_RESULT), ["shell bjkxiqkkt"], id="moved-to-background"),
    pytest.param((MOVED_CALL, MOVED_RESULT, BG_NOTIFICATION), [], id="moved-then-notified"),
])
def test_background_tasks(tmp_path, lines, expected):
    path = tmp_path / "session.jsonl"
    loop.write(path, b"\n".join(lines) + b"\n")
    assert background_tasks(loop.files, path, None) == expected
