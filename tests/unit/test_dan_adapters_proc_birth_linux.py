# codechi:test zut
import os

import pytest

from dan.adapters.proc_os.proc_posix import _read_proc_linux, _SZOMB


@pytest.mark.parametrize("comm,state,ticks,expected", [
    pytest.param("worker", "S", 12345, (1700000123, 450000, False), id="plain"),
    pytest.param(None, None, None, None, id="gone"),
    pytest.param("a) (b c", "R", 250, (1700000002, 500000, False), id="parens"),
    pytest.param("worker", "Z", 250, (1700000002, 500000, True), id="zombie"),
])
def test_read_proc_linux(tmp_path, monkeypatch, comm, state, ticks, expected):
    monkeypatch.setattr(os, "sysconf", {"SC_CLK_TCK": 100}.__getitem__, raising=False)
    (tmp_path / "stat").write_text("cpu 1 2 3 4\nbtime 1700000000\nprocesses 42\n")
    if comm is not None:
        (tmp_path / "42").mkdir()
        fields = "1 1 1 0 -1 4194304 10 0 0 0 1 2 0 0 20 0 1 0"
        (tmp_path / "42" / "stat").write_text(f"42 ({comm}) {state} {fields} {ticks}" + " 0" * 30 + "\n")
    result = _read_proc_linux(42, tmp_path)
    if expected is None:
        assert result is None
    else:
        assert result is not None
        code, seconds, micros = result
        assert (seconds, micros, code == _SZOMB) == expected
