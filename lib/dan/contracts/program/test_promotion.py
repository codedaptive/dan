import copy
import json
import os
from pathlib import Path
import shutil
import subprocess

import pytest

from dan.adapters.ccwko import Ccwko
from dan.adapters.files import LocalFiles
from dan.adapters.proc import ProcAdapter
from dan.fakes.promotion import FakePolicy


_folder = os.environ.get("CCWKO_FIXTURES")
_fixtures = [json.loads(path.read_text()) for path in sorted(Path(_folder).glob("*.json"))] if _folder else []
for _fixture in _fixtures:
    if _fixture["name"] == "result_on_closed_order":
        _fixture["request"].append({
            "operation": "evaluate", "transition": "zone", "parent": "develop-1.0", "revision": "r1",
            "scope": "lib", "order": "wo-promo",
            "policy": {"transitions": {"zone": {"default": ["combined-test"]}}},
        })
        _fixture["expected"].append({"exit_code": 0, "answer": {
            "ok": True, "eligible": True, "state": "closed", "requirements": [
                {"requirement": "combined-test", "status": "satisfied", "alternatives": [
                    {"name": "combined-test", "revision": "r1", "status": "pass", "result": "c1"}]}],
            "missing": [], "failed": [], "held": [], "stale": [],
        }})
if _fixtures:
    _fixtures.append({
        "name": "recorded_result_lifecycle",
        "policy": {"transitions": {"zone": {"default": ["zone-test"]}}},
        "results": [],
        "request": [
            {"operation": "cut", "id": "wo-promo", "group": "lib", "goal": "promotion fixture",
             "done_when": "results are evaluated", "at": "2026-12-26T09:00:00Z", "actor": "dan"},
            {"operation": "result", "id": "wo-promo", "result_id": "z1", "name": "zone-test",
             "outcome": "fail", "revision": "r1", "scope": "lib", "at": "2026-12-26T10:00:00Z",
             "actor": "dan", "evidence": ["first", "second"]},
            {"operation": "evaluate", "transition": "zone", "parent": "develop-1.0", "revision": "r1",
             "scope": "lib", "order": "wo-promo"},
            {"operation": "result", "id": "wo-promo", "result_id": "z2", "name": "zone-test",
             "outcome": "pass", "revision": "r1", "scope": "lib", "at": "2026-12-26T11:00:00Z",
             "actor": "dan", "evidence": [], "supersedes": "z1"},
            {"operation": "evaluate", "transition": "zone", "parent": "develop-1.0", "revision": "r1",
             "scope": "lib", "order": "wo-promo"},
            {"operation": "result", "id": "wo-promo", "result_id": "z3", "name": "zone-test",
             "outcome": "fail", "revision": "r2", "scope": "lib", "at": "2026-12-26T12:00:00Z",
             "actor": "dan", "evidence": []},
            {"operation": "result", "id": "wo-promo", "result_id": "z4", "name": "zone-test",
             "outcome": "pass", "revision": "r1", "scope": "lib", "at": "2026-12-26T13:00:00Z",
             "actor": "dan", "evidence": []},
            {"operation": "evaluate", "transition": "zone", "parent": "develop-1.0", "revision": "r2",
             "scope": "lib", "order": "wo-promo"},
        ],
        "expected": [
            {"exit_code": 0, "ok": True, "state": "cut", "history_entries": 1},
            {"exit_code": 0, "ok": True, "state": "cut", "history_entries": 1},
            {"exit_code": 0, "answer": {"ok": True, "eligible": False, "state": "cut",
             "requirements": [{"requirement": "zone-test", "status": "failed", "alternatives": [
                 {"name": "zone-test", "revision": "r1", "status": "fail", "result": "z1"}]}],
             "missing": [], "failed": ["zone-test"], "held": [], "stale": []}},
            {"exit_code": 0, "ok": True, "state": "cut", "history_entries": 1},
            {"exit_code": 0, "answer": {"ok": True, "eligible": True, "state": "cut",
             "requirements": [{"requirement": "zone-test", "status": "satisfied", "alternatives": [
                 {"name": "zone-test", "revision": "r1", "status": "pass", "result": "z2"}]}],
             "missing": [], "failed": [], "held": [], "stale": []}},
            {"exit_code": 0, "ok": True, "state": "cut", "history_entries": 1},
            {"exit_code": 0, "ok": True, "state": "cut", "history_entries": 1},
            {"exit_code": 0, "answer": {"ok": True, "eligible": False, "state": "cut",
             "requirements": [{"requirement": "zone-test", "status": "failed", "alternatives": [
                 {"name": "zone-test", "revision": "r2", "status": "fail", "result": "z3"}]}],
             "missing": [], "failed": ["zone-test"], "held": [], "stale": []}},
        ],
    })

if _fixtures:
    _valid = {"operation": "result", "id": "wo-promo", "result_id": "z1", "name": "zone-test",
              "outcome": "pass", "revision": "r1", "scope": "lib", "at": "2026-12-26T10:00:00Z",
              "actor": "dan", "evidence": ["receipt"]}
    _refusals = [
        ({"result_id": ""}, "evidence-missing"),
        ({"result_id": "z2", "at": "not-a-time"}, "bad-time"),
        ({"result_id": "bad/id"}, "bad-id"),
        ({"result_id": "z2", "outcome": "unknown"}, "bad-outcome"),
        ({}, "result-exists"),
        ({"result_id": "z2", "supersedes": "absent"}, "supersedes-unknown"),
        ({"id": "absent", "result_id": "z2"}, "exit 4"),
        ({"result_id": "z2", "missing_store": True}, "exit 5"),
    ]
    for _changes, _outcome in _refusals:
        _fixtures.append({
            "name": f"result_refusal_{_outcome}", "policy": {}, "results": [],
            "request": [
                {"operation": "cut", "id": "wo-promo", "group": "lib", "goal": "promotion fixture",
                 "done_when": "results are recorded", "at": "2026-12-26T09:00:00Z", "actor": "dan"},
                _valid, {**_valid, **_changes},
            ],
            "expected": [
                {"exit_code": 0, "ok": True, "state": "cut", "history_entries": 1},
                {"exit_code": 0, "ok": True, "state": "cut", "history_entries": 1},
                {"rule": _outcome},
            ],
        })


@pytest.fixture(params=_fixtures or [None], ids=lambda case: case["name"] if case else "no-fixtures")
def promotion_case(request):
    if request.param is None:
        pytest.skip("CCWKO_FIXTURES does not name a folder with promotion fixtures")
    return copy.deepcopy(request.param)


@pytest.fixture(params=["ccwko", "fake"])
def promotion_policy(request, promotion_case, tmp_path):
    store = str(tmp_path / "store")
    if request.param == "fake":
        return FakePolicy(_fixtures), store, None
    binary = shutil.which("ccwko")
    if binary is None:
        pytest.skip("ccwko not on PATH")
    probe = subprocess.run([binary, "result"], capture_output=True, text=True, check=False)
    if "unknown command" in (probe.stdout + probe.stderr).lower():
        pytest.skip("ccwko on PATH has no result command")

    def lifecycle(step):
        argv = [binary, step["operation"], step["id"], "--store", store, "--json"]
        for key, value in step.items():
            if key == "removal":
                argv.extend(["--removed"] if value == "removed" else ["--kept", str(value)])
            elif key not in ("operation", "id"):
                argv.extend(["--" + key.replace("_", "-"), str(value)])
        completed = subprocess.run(argv, capture_output=True, text=True, check=False)
        assert completed.returncode == 0, completed.stdout + completed.stderr
        assert json.loads(completed.stdout)["ok"] is True

    return Ccwko(ProcAdapter(), LocalFiles(), binary), store, lifecycle
