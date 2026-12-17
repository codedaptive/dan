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


@pytest.mark.parametrize("lines, expected", [
    pytest.param((BG_CALL, BG_ERROR, BG_BLOB_CALL, BG_BLOB_ERROR), [], id="compact-error"),
    pytest.param((BG_CALL, BG_ERROR.replace(b'"is_error":true', b'"is_error": true'), BG_BLOB_CALL,
                  BG_BLOB_ERROR.replace(b'"is_error":true', b'"is_error": true')), [], id="spaced-error"),
    pytest.param((BG_CALL, BG_STARTED), ["Preflight flagged-lane filter"], id="ordinary-result"),
    pytest.param((BG_CALL, BG_STARTED, BG_NOTIFICATION), [], id="notification"),
])
def test_background_tasks(tmp_path, lines, expected):
    path = tmp_path / "session.jsonl"
    loop.write(path, b"\n".join(lines) + b"\n")
    assert background_tasks(loop.files, path, None) == expected
