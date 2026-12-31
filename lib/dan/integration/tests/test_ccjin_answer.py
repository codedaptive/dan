# codechi:test zit
import json
import os

import pytest

from dan.adapters.ccjin import Ccjin
from dan.fakes.clock import FakeClock
from dan.fakes.proc import FakeProc
from dan.model.errors import JinError
from dan.model.process import Result


class _UnreadableAnswer:
    def run(self, argv, *, stdout_log=None, **_):
        if argv[0] == "ccting":
            return Result(0)
        with open(stdout_log, "wb") as answer:
            answer.truncate(300 * 1024 * 1024)
        os.chmod(stdout_log, 0)
        return Result(0)


def _synced_proc():
    proc = FakeProc(FakeClock())
    proc.programs["ccting"] = lambda call: (0, Result(0))
    return proc


def _small_answer():
    proc = _synced_proc()
    proc.programs["ccjin"] = lambda call: (0, Result(0, b"x" * 4096))
    return proc


@pytest.mark.parametrize("operation", ["prove", "proven", "tests_for"])
@pytest.mark.parametrize("proc,cap,size_part,cap_part", [
    pytest.param(_small_answer, 1024, "answer is 4096 bytes", "over the 1024-byte cap", id="small-cap"),
    pytest.param(_UnreadableAnswer, None, "answer is 314572800 bytes", "over the 268435456-byte cap",
                 id="300mb-never-read"),
])
def test_answer_cap(tmp_path, operation, proc, cap, size_part, cap_part):
    jin = Ccjin(proc(), "ccjin") if cap is None else Ccjin(proc(), "ccjin", answer_cap=cap)
    with pytest.raises(JinError) as error:
        if operation == "prove":
            jin.prove(tmp_path, level="zut")
        elif operation == "proven":
            jin.proven(tmp_path, level="zut")
        else:
            jin.tests_for(tmp_path, ["a.py"])
    assert size_part in str(error.value)
    assert cap_part in str(error.value)


def _proof(code):
    return json.dumps({"exit": code, "inventory": None, "answered": 0, "ran": 0, "remaining": int(code == 5),
                       "tests": [], "refusal": None, "findings": [], "feedback": []}).encode()


@pytest.mark.parametrize("exits,expected", [
    pytest.param([5, 0], 5, id="exit-5-once"),
])
def test_prove_tries(tmp_path, exits, expected):
    proc, calls = _synced_proc(), []

    def ccjin(call):
        code = exits[len(calls)]
        calls.append(call.argv)
        return 0, Result(code, _proof(code))
    proc.programs["ccjin"] = ccjin
    assert Ccjin(proc, "ccjin").prove(tmp_path, level="zut")["exit"] == expected
    assert len(calls) == 1


@pytest.mark.parametrize("code,body,zone,expected", [
    pytest.param(0, b'{"exit":0,"findings":[]}', None, {"exit": 0, "findings": []}, id="proven"),
    pytest.param(1, b'{"exit":1,"findings":["not proven"]}', "dan",
                 {"exit": 1, "findings": ["not proven"]}, id="not-proven-zone"),
    pytest.param(4, b'{"exit":4}', None, None, id="tool-fault"),
    pytest.param(0, b'not json', None, None, id="invalid-json"),
    pytest.param(0, b'[]', None, None, id="non-object"),
    pytest.param(1, b'{"exit":0}', None, None, id="exit-mismatch"),
    pytest.param(0, b'{"exit":0}', None, None, id="no-findings"),
    pytest.param(1, b'{"exit":1,"findings":"not proven"}', None, None, id="findings-not-list"),
    pytest.param(5, b'{"exit":5}', None, None, id="undocumented-exit"),
])
def test_proven(tmp_path, code, body, zone, expected):
    proc, calls = _synced_proc(), []

    def ccjin(call):
        calls.append(call)
        return 0, Result(code, body)

    proc.programs["ccjin"] = ccjin
    jin = Ccjin(proc, "ccjin")
    if expected is None:
        with pytest.raises(JinError):
            jin.proven(tmp_path, level="zut", zone=zone, env={"EXAMPLE": "value"})
    else:
        assert jin.proven(tmp_path, level="zut", zone=zone, env={"EXAMPLE": "value"}) == expected
    words = ("ccjin", "proven", "--level", "zut") + (("--zone", zone) if zone else ()) + ("--json",)
    assert len(calls) == 1
    assert calls[0].argv == words
    assert calls[0].cwd == str(tmp_path)
    assert calls[0].env == {"EXAMPLE": "value"}
