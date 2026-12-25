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


AGENT_CALL = (b'{"type":"assistant","message":{"content":[{"type":"tool_use","id":"agent-use",'
              b'"name":"Agent","input":{"description":"Run agent tests","prompt":"run tests",'
              b'"run_in_background":true}}]}}')
AGENT_RESULT = (b'{"type":"user","message":{"content":[{"type":"tool_result","tool_use_id":"agent-use",'
                b'"content":"Async agent launched successfully.\\nagentId: agent123"}]},'
                b'"toolUseResult":{"status":"async_launched","agentId":"agent123"}}')
BASH_CALL = (b'{"type":"assistant","message":{"content":[{"type":"tool_use","id":"bash-use",'
             b'"name":"Bash","input":{"command":"run tests","description":"Run shell tests",'
             b'"run_in_background":true}}]}}')
BASH_RESULT = (b'{"type":"user","message":{"content":[{"type":"tool_result","tool_use_id":"bash-use",'
               b'"content":"Command running in background with ID: bash123. Output is being written to: /tmp/output"}]},'
               b'"toolUseResult":{"backgroundTaskId":"bash123"}}')
TASK_ID_NOTIFICATION = (b'{"type":"user","message":{"content":"<task-notification><task-id>agent123</task-id>'
                        b'<status>completed</status></task-notification>"}}')
TASKSTOP_CALL = (b'{"type":"assistant","message":{"content":[{"type":"tool_use","id":"stop-use",'
                 b'"name":"TaskStop","input":{"task_id":"TASK_ID"}}]}}')
TASKSTOP_RESULT = (b'{"type":"user","message":{"content":[{"type":"tool_result","tool_use_id":"stop-use",'
                   b'"content":"Successfully stopped task: TASK_ID (run tests)"}]},'
                   b'"toolUseResult":{"message":"Successfully stopped task: TASK_ID (run tests)",'
                   b'"task_id":"TASK_ID","task_type":"TASK_TYPE"}}')


@pytest.mark.parametrize("lines, expected", [
    pytest.param((BG_CALL, BG_ERROR, BG_BLOB_CALL, BG_BLOB_ERROR), [], id="compact-error"),
    pytest.param((BG_CALL, BG_ERROR.replace(b'"is_error":true', b'"is_error": true'), BG_BLOB_CALL,
                  BG_BLOB_ERROR.replace(b'"is_error":true', b'"is_error": true')), [], id="spaced-error"),
    pytest.param((BG_CALL, BG_STARTED), ["Preflight flagged-lane filter"], id="ordinary-result"),
    pytest.param((BG_BLOB_CALL,), [], id="blob-call-does-not-start"),
    pytest.param((BG_CALL, BG_STARTED, BG_NOTIFICATION), [], id="notification"),
    pytest.param((MOVED_CALL, MOVED_RESULT), ["shell bjkxiqkkt"], id="moved-to-background"),
    pytest.param((MOVED_CALL, MOVED_RESULT.replace(b'"backgroundTaskId":"bjkxiqkkt",', b'')),
                 [], id="moved-text-without-task-id"),
    pytest.param((MOVED_CALL, MOVED_RESULT, BG_NOTIFICATION), [], id="moved-then-notified"),
    pytest.param((AGENT_CALL, AGENT_RESULT, BASH_CALL, BASH_RESULT,
                  AGENT_CALL.replace(b"agent-use", b"agent-use-2").replace(b"Run agent tests", b"Run lint"),
                  AGENT_RESULT.replace(b"agent-use", b"agent-use-2").replace(b"agent123", b"agent456"),
                  TASK_ID_NOTIFICATION),
                 ["Run shell tests", "Run lint"], id="completed-task-id-only"),
    pytest.param((BASH_CALL, BASH_RESULT, AGENT_CALL, AGENT_RESULT,
                  BASH_CALL.replace(b"bash-use", b"bash-use-2").replace(b"Run shell tests", b"Run lint"),
                  BASH_RESULT.replace(b"bash-use", b"bash-use-2").replace(b"bash123", b"bash456"),
                  TASKSTOP_CALL.replace(b"TASK_ID", b"bash123"),
                  TASKSTOP_RESULT.replace(b"TASK_ID", b"bash123").replace(b"TASK_TYPE", b"local_bash")),
                 ["Run agent tests", "Run lint"], id="bash-taskstop"),
    pytest.param((AGENT_CALL, AGENT_RESULT, TASKSTOP_CALL.replace(b"TASK_ID", b"agent123"),
                  TASKSTOP_RESULT.replace(b"TASK_ID", b"agent123").replace(b"TASK_TYPE", b"local_agent")),
                 [], id="agent-taskstop"),
    pytest.param((AGENT_CALL, AGENT_RESULT), ["Run agent tests"], id="still-running"),
])
def test_background_tasks(tmp_path, lines, expected):
    path = tmp_path / "session.jsonl"
    loop.write(path, b"\n".join(lines) + b"\n")
    assert background_tasks(loop.files, path, None) == expected
