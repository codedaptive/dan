# codechi:test zut
import json

import pytest

from dan.model.process import Result


COMPLETE = {"initialized": True, "version": "1.1.2", "projectPath": "/w/repo",
            "lastIndexed": "2026-12-18T07:50:51.637Z",
            "pendingChanges": {"added": 0, "modified": 0, "removed": 0},
            "rebuildInProgress": False,
            "index": {"builtWithVersion": "1.1.2", "state": "complete", "pendingRefs": 0,
                      "filesNeedingReindex": 0}}


@pytest.mark.parametrize("code,body,duration,expected", [
    pytest.param(0, {"initialized": False, "version": "1.1.2", "projectPath": "/w/repo",
                     "indexPath": "/w/repo/.ccting", "lastIndexed": None}, 0, True, id="uninitialized"),
    pytest.param(75, {"indexBuild": "building", "root": "/w/repo",
                      "message": "Ting is building the index for /w/repo. It is not ready yet; use your built-in tools (Read/Grep/Glob) for this codebase meanwhile, and retry Ting here later; a large repository takes minutes to build."}, 0, False, id="building"),
    pytest.param(0, COMPLETE, 0, True, id="complete"),
    pytest.param(0, COMPLETE | {"rebuildInProgress": True}, 0, False, id="rebuilding"),
    pytest.param(None, None, 0, True, id="missing"),
    pytest.param(0, COMPLETE, 31, False, id="timeout"),
])
def test_ting_index_ready(ports, code, body, duration, expected):
    from dan.buildq.slot.ting_index import TingIndex

    reports = []
    ports.report = reports.append
    if code is not None:
        ports.proc.programs["ccting"] = lambda call: (duration, Result(code, json.dumps(body).encode()))
    start = ports.clock.monotonic()
    assert TingIndex(ports.proc, "ccting").ready("/w/repo") is expected
    assert ports.clock.monotonic() - start <= 30
    if duration:
        assert ports.clock.monotonic() - start >= 29.9
    assert reports == []
    if code is not None:
        calls = [list(p.invocation.argv) for p in ports.proc.processes.values()]
        assert calls == [["ccting", "status", "--json", "/w/repo"]]
