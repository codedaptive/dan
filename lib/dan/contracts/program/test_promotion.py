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


def _zone_answer(revision, status, result):
    failed = [] if status == "pass" else ["zone-test"]
    requirement = {"requirement": "zone-test", "status": "failed" if failed else "satisfied",
                   "alternatives": [{"name": "zone-test", "revision": revision, "status": status, "result": result}]}
    return {"exit_code": 0, "answer": {"ok": True, "eligible": not failed, "state": "cut",
            "requirements": [requirement], "missing": [], "failed": failed, "held": [], "stale": []}}


_closed = next((fixture for fixture in _fixtures if fixture["name"] == "result_on_closed_order"), None)
if _closed is not None:
    _cut, _valid, _on_cut = _closed["request"][0], _closed["request"][-1], _closed["expected"][0]
    _zone = {**_valid, "name": "zone-test", "evidence": []}
    _evaluate = {"operation": "evaluate", "transition": "zone", "parent": "develop-1.0", "revision": "r1",
                 "scope": "lib", "order": "wo-promo"}
    _fixtures.append({
        "name": "dan_recorded_result_lifecycle",
        "policy": {"transitions": {"zone": {"default": ["zone-test"]}}},
        "results": [],
        "request": [
            _cut,
            {**_zone, "result_id": "z1", "outcome": "fail", "evidence": ["first", "second"]},
            _evaluate,
            {**_zone, "result_id": "z2", "at": "2026-12-26T11:00:00Z", "supersedes": "z1"},
            _evaluate,
            {**_zone, "result_id": "z3", "outcome": "fail", "revision": "r2", "at": "2026-12-26T12:00:00Z"},
            {**_zone, "result_id": "z4", "at": "2026-12-26T13:00:00Z"},
            {**_evaluate, "revision": "r2"},
        ],
        "expected": [
            _on_cut, _on_cut, _zone_answer("r1", "fail", "z1"), _on_cut, _zone_answer("r1", "pass", "z2"),
            _on_cut, _on_cut, _zone_answer("r2", "fail", "z3"),
        ],
    })
    for _changes, _outcome in [
        ({"result_id": ""}, "evidence-missing"),
        ({"result_id": "z2", "at": "not-a-time"}, "bad-time"),
        ({"result_id": "bad/id"}, "bad-id"),
        ({"result_id": "z2", "outcome": "unknown"}, "bad-outcome"),
        ({}, "result-exists"),
        ({"result_id": "z2", "supersedes": "absent"}, "supersedes-unknown"),
        ({"id": "absent", "result_id": "z2"}, "exit 4"),
        ({"result_id": "z2", "missing_store": True}, "exit 5"),
    ]:
        _fixtures.append({
            "name": f"dan_result_refusal_{_outcome}", "policy": {}, "results": [],
            "request": [_cut, _valid, {**_valid, **_changes}],
            "expected": [_on_cut, _on_cut, {"rule": _outcome}],
        })


@pytest.fixture(params=_fixtures or [None], ids=lambda case: case["name"] if case else "no-fixtures")
def promotion_case(request):
    if request.param is None:
        pytest.skip("no fixtures: CCWKO_FIXTURES does not name a folder with promotion fixtures")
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

    def ccwko(*words):
        completed = subprocess.run([binary, *words, "--store", store, "--json"],
                                   capture_output=True, text=True, check=False)
        assert completed.returncode == 0, completed.stdout + completed.stderr
        answer = json.loads(completed.stdout)
        assert answer["ok"] is True
        return answer

    def lifecycle(step, expected):
        if step["operation"] != "result":
            words = [step["operation"], step["id"]]
            for key, value in step.items():
                if key == "removal":
                    words.extend(["--removed"] if value == "removed" else ["--kept", str(value)])
                elif key not in ("operation", "id"):
                    words.extend(["--" + key.replace("_", "-"), str(value)])
            ccwko(*words)
        record = ccwko("show", step["id"])["record"]
        assert record["state"] == expected["state"]
        assert len(record["history"]) == expected["history_entries"]
        if "removal" in expected:
            assert record["history"][-1]["event"]["step"]["close"]["removal"] == expected["removal"]

    return Ccwko(ProcAdapter(), LocalFiles(), binary), store, lifecycle
