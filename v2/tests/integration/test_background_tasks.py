"""Background task tracking over transcript records."""
import pytest

from codeteam2.scheduler.background_tasks import background_tasks
from conftest import (BG_BLOB_CALL, BG_BLOB_ERROR, BG_CALL, BG_ERROR, BG_NOTIFICATION,
                      BG_STARTED, integration_module)

pytestmark = integration_module


@pytest.mark.parametrize("lines, expected", [
    pytest.param((BG_CALL, BG_ERROR, BG_BLOB_CALL, BG_BLOB_ERROR), [], id="compact-error"),
    pytest.param((BG_CALL, BG_ERROR.replace(b'"is_error":true', b'"is_error": true'), BG_BLOB_CALL,
                  BG_BLOB_ERROR.replace(b'"is_error":true', b'"is_error": true')), [], id="spaced-error"),
    pytest.param((BG_CALL, BG_STARTED), ["Preflight flagged-lane filter"], id="ordinary-result"),
    pytest.param((BG_CALL, BG_STARTED, BG_NOTIFICATION), [], id="notification"),
])
def test_background_tasks(tmp_path, lines, expected):
    path = tmp_path / "session.jsonl"
    path.write_bytes(b"\n".join(lines) + b"\n")
    assert background_tasks(path, None) == expected
