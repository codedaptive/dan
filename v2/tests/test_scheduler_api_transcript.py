import json
import os

import pytest

from codeteam2.scheduler.model_family import model_family
from codeteam2.scheduler.pending_request import pending_request
from codeteam2.scheduler.last_request_model import last_request_model
from codeteam2.scheduler.finished_turn import finished_turn
from codeteam2.scheduler.waiting_helpers import waiting_helpers


REQUEST = {"type": "api-request", "timestamp": "2026-12-02T10:00:00.000Z",
           "params": {"model": "claude-opus-5-5"}}
ANSWER = {"type": "assistant", "timestamp": "2026-12-02T10:00:00.000Z",
          "message": {"model": "claude-opus-5-5", "content": [{"type": "text", "text": "done"}]}}
ERROR = {"type": "assistant", "timestamp": "2026-12-02T10:01:00.000Z", "isApiErrorMessage": True,
         "message": {"model": "<synthetic>", "content": [{"type": "text", "text": "API error"}]}}


@pytest.mark.parametrize("model, expected", [
    ("claude-opus-5-5", "opus"), ("claude-haiku-5-5", "haiku"),
    ("claude-sonnet-4-5-20250929", "sonnet"), ("claude-custom-model-3", "custom-model"),
    (None, None), ("", None), ("<synthetic>", None),
])
def test_model_family(model, expected):
    assert model_family(model) == expected


@pytest.mark.parametrize("records, expected", [
    ([ANSWER, REQUEST], (1796205600.0, "claude-opus-5-5")),
    ([REQUEST, ANSWER], None), ([], None),
])
def test_pending_request(tmp_path, records, expected):
    path = tmp_path / "session.jsonl"
    path.write_text("".join(json.dumps(record) + "\n" for record in records))
    assert pending_request(path) == expected


@pytest.mark.parametrize("records, expected", [
    ([REQUEST, ANSWER], "claude-opus-5-5"),
    ([ANSWER], None),
    ([REQUEST, {"type": "api-request", "timestamp": "2026-12-02T10:01:00.000Z",
                "params": {"model": "claude-haiku-5-5"}}, ANSWER], "claude-haiku-5-5"),
])
def test_last_request_model(tmp_path, records, expected):
    path = tmp_path / "session.jsonl"
    path.write_text("".join(json.dumps(record) + "\n" for record in records))
    assert last_request_model(path) == expected


@pytest.mark.parametrize("records, expected", [
    ([REQUEST, ANSWER], (1796205600.0, "claude-opus-5-5")),
    ([ANSWER, ERROR], None),
    ([ERROR, ANSWER], (1796205600.0, "claude-opus-5-5")),
    ([REQUEST], None),
])
def test_finished_turn(tmp_path, records, expected):
    path = tmp_path / "session.jsonl"
    path.write_text("".join(json.dumps(record) + "\n" for record in records))
    assert finished_turn(path) == expected


@pytest.mark.parametrize("started_at, now, mtime, expected", [
    (None, 1796206600, 1796206500, [
        {"id": "a", "description": "parent", "since": 1796205600.0, "family": "opus",
         "top": "a", "top_description": "parent"},
        {"id": "b", "description": "child", "since": 1796205600.0, "family": "opus",
         "top": "a", "top_description": "parent"},
    ]),
    (None, 1796206500, 1796206500, []),
    (1796206501, 1796206600, 1796206500, []),
])
def test_waiting_helpers(tmp_path, started_at, now, mtime, expected):
    transcript = tmp_path / "session.jsonl"
    transcript.touch()
    subagents = tmp_path / "session" / "subagents"
    subagents.mkdir(parents=True)
    for agent, meta in [("b", {"description": "child", "parentAgentId": "a"}),
                        ("a", {"description": "parent"})]:
        path = subagents / f"agent-{agent}.jsonl"
        path.write_text(json.dumps(REQUEST) + "\n")
        os.utime(path, (mtime, mtime))
        (subagents / f"agent-{agent}.meta.json").write_text(json.dumps(meta))
    assert waiting_helpers(transcript, started_at, now) == expected
