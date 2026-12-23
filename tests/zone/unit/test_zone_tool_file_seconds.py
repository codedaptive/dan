# codechi:test zut
"""Per-file seconds parsed from test-one leg output."""
import pytest
from dan.zone._file_seconds import _file_seconds
from dan.zone.read_test_seconds import read_test_seconds


@pytest.mark.parametrize("lines,expected", [
    pytest.param([
        "test-one: run /p -m pytest -q -p no:cacheprovider --rootdir=. --durations=0 --durations-min=0 pkg",
        "0.01s setup pkg/test_a.py::t1", "0.10s call pkg/test_a.py::t1", "0.02s teardown pkg/test_a.py::t1",
        "0.15s setup pkg/test_a.py::t2", "0.02s call pkg/test_a.py::t2", "0.03s teardown pkg/test_a.py::t2",
    ], {"pkg/test_a.py": 0.33}, id="pytest-phases"),
    pytest.param([
        "test-one: run /p -m pytest --rootdir=. pkg", "0.14s call pkg/test_a.py::t1",
        "test-one: run /p -m pytest --rootdir=. pkg", "0.22s call pkg/test_a.py::t2",
    ], {"pkg/test_a.py": 0.36}, id="same-file-two-legs"),
    pytest.param([
        "test-one: run /p tests/unit/land-a.py", "ok   tests/unit/land-a.py (1.5 s)",
        "test-one: run bash zone/tests/x.sh", "FAIL zone/tests/x.sh (exit 1, 2.25 s)",
    ], {"zone/tests/x.sh": 2.25, "tests/unit/land-a.py": 1.5}, id="script-and-shell"),
    pytest.param([
        "test-one: run /p -m pytest --rootdir=. pkg", "0.12s call pkg/test_a.py::t1", "ok   pkg (3.0 s)",
    ], {"pkg/test_a.py": 0.12}, id="pytest-leg-time-excluded"),
    pytest.param([
        "test-one: run /p -m pytest --rootdir=. pkg", "0.146s call pkg/test_a.py::t1",
        "0.604s call pkg/test_b.py::t1", "0.206s call pkg/test_c.py::t1",
    ], {"pkg/test_b.py": 0.60, "pkg/test_c.py": 0.21, "pkg/test_a.py": 0.15}, id="rounded-largest-first"),
    pytest.param([
        "test-one: run /p -m pytest --rootdir=sub sub", "0.20s call test_b.py::t1",
    ], {"sub/test_b.py": 0.20}, id="rootdir-equals"),
    pytest.param([
        "test-one: run /p -m pytest --rootdir=. --rootdir sub sub", "0.20s call test_b.py::t1",
    ], {"sub/test_b.py": 0.20}, id="last-rootdir-separated"),
    pytest.param([
        "test-one: run /p -m pytest --rootdir sub --rootdir=. pkg", "0.20s call test_b.py::t1",
    ], {"test_b.py": 0.20}, id="last-rootdir-equals"),
    pytest.param([
        "test-one: run /p -m pytest pkg", "0.20s call pkg/test_b.py::t1",
    ], {"pkg/test_b.py": 0.20}, id="no-rootdir"),
    pytest.param(["0.20s call pkg/test_b.py::t1"], {"pkg/test_b.py": 0.20}, id="without-leg"),
    pytest.param([
        "0.20s call pkg/test_b.py::t1", "test-one: run /p -m pytest --rootdir=sub sub",
        "0.30s call test_b.py::t1",
    ], {"sub/test_b.py": 0.30, "pkg/test_b.py": 0.20}, id="before-later-leg"),
    pytest.param([], {}, id="no-legs"),
])
def test_file_seconds(tmp_path, lines, expected):
    assert list(_file_seconds(lines, tmp_path).items()) == list(expected.items())


@pytest.mark.parametrize("lines,expected", [
    pytest.param([
        "test-one: run /p -m pytest --rootdir=. pkg",
        "0.01s setup pkg/test_a.py::t1", "0.10s call pkg/test_a.py::t1",
        "0.02s teardown pkg/test_a.py::t1", "0.604s call pkg/test_a.py::t2",
        "0.206s call pkg/test_a.py::t3",
    ], {"pkg/test_a.py::t2": 0.60, "pkg/test_a.py::t3": 0.21, "pkg/test_a.py::t1": 0.13},
       id="phases-rounded-largest-first"),
    pytest.param([
        "test-one: run /p -m pytest --rootdir=. pkg", "0.14s call pkg/test_a.py::t1",
        "test-one: run /p -m pytest --rootdir=. pkg", "0.22s teardown pkg/test_a.py::t1",
    ], {"pkg/test_a.py::t1": 0.36}, id="same-test-two-legs"),
    pytest.param([
        "test-one: run /p -m pytest --rootdir=. --rootdir sub sub", "0.20s call test_b.py::t1",
    ], {"sub/test_b.py::t1": 0.20}, id="last-rootdir"),
    pytest.param([
        "test-one: run /p tests/unit/land-a.py", "ok   tests/unit/land-a.py (1.5 s)",
        "test-one: run bash zone/tests/x.sh", "FAIL zone/tests/x.sh (exit 1, 2.25 s)",
    ], {}, id="script-and-shell"),
    pytest.param([
        "test-one: run /p -m pytest pkg", "0.20s call pkg/test_a.py::TestX::test_y[a-b]",
    ], {"pkg/test_a.py::TestX::test_y[a-b]": 0.20}, id="class-param-id"),
    pytest.param(["0.20s call pkg/test_b.py::t1"], {"pkg/test_b.py::t1": 0.20}, id="without-leg"),
    pytest.param([
        "0.20s call pkg/test_b.py::t1", "test-one: run /p -m pytest --rootdir=sub sub",
        "0.30s call test_b.py::t1",
    ], {"sub/test_b.py::t1": 0.30, "pkg/test_b.py::t1": 0.20}, id="before-later-leg"),
    pytest.param([], {}, id="no-lines"),
])
def test_test_seconds(tmp_path, lines, expected):
    assert list(read_test_seconds(lines, tmp_path).items()) == list(expected.items())
