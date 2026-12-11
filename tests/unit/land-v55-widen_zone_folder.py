import importlib
import sys
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_widen_zone_folder_wait")


@pytest.mark.parametrize("case,calls,sleeps", [
    pytest.param("busy", 3, 2, id="busy-then-widens"),
    pytest.param("refused", 1, 0, id="other-error"),
])
def test_widen_zone_folder_wait(tmp_path, monkeypatch, capsys, case, calls, sleeps):
    error = cl.codeteam_jj.JjError("folder busy" if case == "busy" else "folder refused")
    error.answer = {"outcome": case, "exit": 4 if case == "busy" else 3,
                    "lines": ["the lock /repo/.git/wuji/locks/folders.lock is held by pid 4242" if case == "busy"
                              else "ref moved"]}
    widen = Mock(side_effect=[error, error, None] if case == "busy" else [error])
    sleep = Mock()
    monkeypatch.setattr(cl, "codeteam_jj", SimpleNamespace(
        JjError=type(error), zit_lock=lambda *args, **kwargs: nullcontext(), widen_folder=widen,
        _lock_held=cl.codeteam_jj._lock_held))
    monkeypatch.setattr(cl, "time", SimpleNamespace(sleep=sleep))

    cl.widen_zone_folder(SimpleNamespace(repo=tmp_path), "web", tmp_path / "web",
                         paths=["a"], wait=True)

    assert widen.call_count == calls and sleep.call_count == sleeps
    stderr = capsys.readouterr().err
    if case == "busy":
        lines = stderr.splitlines()
        assert len(lines) == 1 and "zone folder web" in lines[0] and "pid 4242" in lines[0]
        assert "not widened" not in stderr
    else:
        assert stderr == "zone folder web not widened: folder refused\n"


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
