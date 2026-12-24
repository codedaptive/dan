# codechi:test zut
from pathlib import Path

import pytest

from dan.landing.checks.rerun_ran_ids import rerun_ran_ids
from landing_cases import memory


@pytest.mark.parametrize("log,expected", [
    pytest.param("0.01s call test_x.py::test_one\n", {"test_x.py::test_one": "passed"}, id="call"),
    pytest.param("FAILED test_x.py::test_one\n0.01s call test_x.py::test_one\n",
                 {"test_x.py::test_one": "failed"}, id="failed-call"),
    pytest.param("ERROR test_x.py::test_one\n0.00s setup test_x.py::test_one\n",
                 {"test_x.py::test_one": "failed"}, id="setup-error"),
    pytest.param("0.00s setup test_x.py::test_one\n0.00s teardown test_x.py::test_one\n",
                 {"test_x.py::test_one": "skipped"}, id="no-call"),
    pytest.param(None, {}, id="missing-record"),
    pytest.param("0.01s call a::t\n1 skipped in 0.10s", {"a::t": "skipped"}, id="in-body-skip"),
    pytest.param("0.00s setup b::s\n0.00s teardown b::s\n0.01s call a::t\n1 passed, 1 skipped in 0.1s",
                 {"a::t": "passed", "b::s": "skipped"}, id="marked-skip-only"),
    pytest.param("FAILED a::t\n0.01s call a::t\n1 failed, 1 skipped in 0.1s",
                 {"a::t": "failed"}, id="failed-with-extra-skip"),
    pytest.param(("0.01s call a::t\n", "0.00s setup a::t\n0.00s teardown a::t\n"),
                 {"a::t": "skipped"}, id="passed-then-skipped"),
])
def test_rerun_ran_ids(log, expected):
    ports = memory()
    folder = Path("/repo")
    logs = (log,) if isinstance(log, str) else log or ()
    for index, text in enumerate(logs):
        ports.files.write_text(folder / f"record{index}.json", f'{{"log": "run{index}.log"}}')
        ports.files.write_text(folder / f"run{index}.log", text)
    records = [f"record{index}.json" for index in range(max(len(logs), 1))]
    assert rerun_ran_ids(ports, folder, {"records": records}) == expected
