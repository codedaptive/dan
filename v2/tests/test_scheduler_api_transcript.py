# codechi:test rit
import json

import pytest
from dan.scheduler.finished_turn import finished_turn
from dan.scheduler.last_request_model import last_request_model
from dan.scheduler.model_family import model_family
from dan.scheduler.pending_request import pending_request
from dan.scheduler.waiting_helpers import waiting_helpers
from dan.testing import scheduler as loop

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
    loop.write(path, "".join(json.dumps(record) + "\n" for record in records))
    assert pending_request(loop.files, path) == expected


@pytest.mark.parametrize("records, expected", [
    ([REQUEST, ANSWER], "claude-opus-5-5"),
    ([ANSWER], None),
    ([REQUEST, {"type": "api-request", "timestamp": "2026-12-02T10:01:00.000Z",
                "params": {"model": "claude-haiku-5-5"}}, ANSWER], "claude-haiku-5-5"),
])
def test_last_request_model(tmp_path, records, expected):
    path = tmp_path / "session.jsonl"
    loop.write(path, "".join(json.dumps(record) + "\n" for record in records))
    assert last_request_model(loop.files, path) == expected


@pytest.mark.parametrize("records, expected", [
    ([REQUEST, ANSWER], (1796205600.0, "claude-opus-5-5")),
    ([ANSWER, ERROR], None),
    ([ERROR, ANSWER], (1796205600.0, "claude-opus-5-5")),
    ([REQUEST], None),
])
def test_finished_turn(tmp_path, records, expected):
    path = tmp_path / "session.jsonl"
    loop.write(path, "".join(json.dumps(record) + "\n" for record in records))
    assert finished_turn(loop.files, path) == expected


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
    loop.write(transcript, "")
    subagents = tmp_path / "session" / "subagents"
    loop.files.ensure_folder(subagents)
    for agent, meta in [("b", {"description": "child", "parentAgentId": "a"}),
                        ("a", {"description": "parent"})]:
        path = subagents / f"agent-{agent}.jsonl"
        loop.write(path, json.dumps(REQUEST) + "\n", mtime=mtime)

        loop.write((subagents / f"agent-{agent}.meta.json"), json.dumps(meta))
    assert waiting_helpers(loop.files, transcript, started_at, now) == expected


@pytest.mark.parametrize("first_now, first_expected", [
    (1796206600, [
        {"id": "a", "description": "parent", "since": 1796205600.0, "family": "opus",
         "top": "a", "top_description": "parent"},
        {"id": "b", "description": "child", "since": 1796205600.0, "family": "opus",
         "top": "a", "top_description": "parent"},
    ]),
    (1796206500, []),
])
def test_waiting_helpers_reuses_unchanged_reads(tmp_path, first_now, first_expected):
    class RecordingFiles:
        def __init__(self, files):
            self.files = files
            self.opened = []

        def __getattr__(self, name):
            method = getattr(self.files, name)
            if name not in {"read_bytes", "lines", "read_text", "binary_lines"}:
                return method

            def read(path, *args, **kwargs):
                self.opened.append(path)
                return method(path, *args, **kwargs)

            return read

    transcript = tmp_path / "session.jsonl"
    loop.write(transcript, "")
    subagents = tmp_path / "session" / "subagents"
    loop.files.ensure_folder(subagents)
    for agent, meta in [("b", {"description": "child", "parentAgentId": "a"}),
                        ("a", {"description": "parent"})]:
        loop.write(subagents / f"agent-{agent}.jsonl", json.dumps(REQUEST) + "\n", mtime=1796206500)
        loop.write(subagents / f"agent-{agent}.meta.json", json.dumps(meta))
    files = RecordingFiles(loop.files)
    reads = {}
    assert waiting_helpers(files, transcript, None, first_now, reads=reads) == first_expected
    assert set(files.opened) >= {subagents / "agent-a.jsonl", subagents / "agent-b.jsonl"}
    files.opened.clear()
    assert waiting_helpers(files, transcript, None, 1796206600, reads=reads) == [
        {"id": "a", "description": "parent", "since": 1796205600.0, "family": "opus",
         "top": "a", "top_description": "parent"},
        {"id": "b", "description": "child", "since": 1796205600.0, "family": "opus",
         "top": "a", "top_description": "parent"},
    ]
    assert not {subagents / "agent-a.jsonl", subagents / "agent-b.jsonl"}.intersection(files.opened)
