# codechi:test zut
import json
from pathlib import Path

import pytest

from dan.buildq.runner.proof import proof_fields
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles

LOG = Path("/q/T.log")


def _proof(*outcomes):
    rows = [dict(test=f"t{i}", result_id=f"r{i}", outcome=o, answered=False, disputed=False, seconds=0)
            for i, o in enumerate(outcomes)]
    skipped = outcomes.count("skipped")
    return json.dumps(dict(exit=0, inventory=len(rows), answered=0, ran=len(rows) - skipped, skipped=skipped,
                           remaining=0, tests=rows, refusal=None, findings=[], feedback=[]))


def _broken(reason, **extra):
    return {"state": "broken", "reason": reason, **extra}


@pytest.mark.parametrize("code, body, job, expected", [
    pytest.param("unknown", json.dumps({"exit": 5, "refusal": None, "remaining": 3149}), {},
                 _broken("Jin's report gave exit 5; 3149 tests remaining."), id="unknown-exit-5-remaining"),
    pytest.param("unknown", json.dumps({"exit": 5, "refusal": "tracer unavailable", "remaining": 3}), {},
                 _broken("Jin's report gave exit 5; refusal: tracer unavailable; 3 tests remaining."),
                 id="unknown-exit-5-refusal-remaining"),
    pytest.param("unknown", _proof("pass"), {}, _broken("Jin's report gave exit 0."), id="unknown-exit-0-proof"),
    pytest.param("unknown", "garbage", {},
                 _broken("ccjin prove gave no exit of its own (exit unknown)."), id="unknown-garbage"),
    pytest.param(5, json.dumps({"refusal": "tracer unavailable"}), {"repeats": 3},
                 _broken("Jin could not answer: tracer unavailable"), id="exit-5-refusal-string"),
    pytest.param(5, json.dumps({"refusal": {"message": "record first", "files": ["a", "b"]}}), {"repeats": 3},
                 _broken("Jin could not answer: record first (files: a, b)"), id="exit-5-refusal-object"),
    pytest.param(5, "garbage", {"repeats": 3},
                 _broken("Jin could not answer: ccjin prove still exited 5 after 4 tries."), id="exit-5-no-readable-log"),
    pytest.param(5, None, {"repeats": 1},
                 _broken("Jin could not answer: ccjin prove still exited 5 after 2 tries."), id="exit-5-no-log"),
    pytest.param(3, json.dumps({"refusal": "record first"}), {}, _broken("record first"), id="exit-3-unchanged"),
    pytest.param(4, json.dumps({"refusal": None}), {}, _broken("ccjin prove reported an error."),
                 id="exit-4-unchanged"),
    pytest.param(0, _proof("skipped", "skipped"), {},
                 _broken("ccjin prove proved nothing: all 2 tests it ran were skipped.", result="SKIPPED"),
                 id="exit-0-all-skipped"),
    pytest.param(0, _proof(), {}, {"state": "done", "result": "PASS", "result_ids": []}, id="exit-0-no-rows-passes"),
    pytest.param(0, _proof("skipped", "pass", "skipped"), {},
                 {"state": "done", "result": "PASS", "result_ids": ["r1"]}, id="exit-0-pass-plus-skips"),
])
def test_proof_fields(code, body, job, expected):
    files = FakeFiles(Path("/q"), clock=FakeClock())
    if body is not None:
        files.write_text(LOG, "stderr line\n" + body + "\n")
    assert proof_fields(files, LOG, job | {"worktree": "/tree"}, code) == expected
