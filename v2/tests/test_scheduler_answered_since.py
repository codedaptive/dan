# codechi:test zut
import json
from pathlib import Path

import pytest
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.scheduler.answered_since import answered_since
from dan.timefmt.epoch import epoch

BEFORE = "2026-12-28T15:36:29.000Z"
SINCE = "2026-12-28T15:36:30.000Z"
AFTER = "2026-12-28T15:36:31.000Z"
LATER = "2026-12-28T15:36:32.000Z"


def answer(at):
    return {"type": "assistant", "timestamp": at, "message": {"model": "model", "content": "answer"}}


def api_error(at):
    return {"type": "assistant", "timestamp": at, "isApiErrorMessage": True,
            "message": {"model": "<synthetic>", "content": "error"}}


@pytest.mark.parametrize("records, expected", [
    pytest.param([answer(SINCE)], True, id="answer-at-since"),
    pytest.param([answer(BEFORE)], False, id="answer-before-since"),
    pytest.param(None, False, id="no-path"),
    pytest.param([api_error(AFTER)], False, id="api-error-only"),
    pytest.param([answer(AFTER), api_error(LATER)], True, id="answer-then-api-error"),
    pytest.param([{"type": "user", "timestamp": AFTER, "message": {"content": "first prompt"}}], False,
                 id="user-record-only"),
])
def test_answered_since(records, expected):
    files = FakeFiles("/t", clock=FakeClock())
    path = None
    if records is not None:
        path = Path("/t/transcript.jsonl")
        files.write_text(path, "".join(json.dumps(record) + "\n" for record in records))
    assert answered_since(files, path, epoch(SINCE)) is expected
