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


@pytest.mark.parametrize("code,body,expected", [
    pytest.param(0, {"initialized": False, "version": "1.1.2", "projectPath": "/w/repo",
                     "indexPath": "/w/repo/.ccting", "lastIndexed": None}, True, id="uninitialized"),
    pytest.param(75, {"indexBuild": "building", "root": "/w/repo",
                      "message": "Ting is building the index for /w/repo. It is not ready yet; use your built-in tools (Read/Grep/Glob) for this codebase meanwhile, and retry Ting here later; a large repository takes minutes to build."}, False, id="building"),
    pytest.param(0, COMPLETE, True, id="complete"),
    pytest.param(0, COMPLETE | {"rebuildInProgress": True}, False, id="rebuilding"),
    pytest.param(None, None, True, id="missing"),
])
def test_ting_index_ready(ports, code, body, expected):
    from dan.buildq.slot.ting_index import TingIndex

    if code is not None:
        ports.proc.programs["ccting"] = lambda call: (0, Result(code, json.dumps(body).encode()))
    assert TingIndex(ports.proc, "ccting").ready("/w/repo") is expected
    if code is not None:
        calls = [list(p.invocation.argv) for p in ports.proc.processes.values()]
        assert calls == [["ccting", "status", "--json", "/w/repo"]]
