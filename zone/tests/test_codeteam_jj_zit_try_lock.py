"""The public non-blocking ZIT lock contract."""

from contextlib import contextmanager, nullcontext

import pytest


@pytest.mark.parametrize("zone,acquired,error,message,expected", [
    pytest.param("zone/a", True, None, None,
                 [("enter", "codeteam-zit-zone%2Fa.lock"), ("body", None),
                  ("exit", "codeteam-zit-zone%2Fa.lock")], id="free"),
    pytest.param("zone/a", False, "JjError", None,
                 [("enter", "codeteam-zit-zone%2Fa.lock"),
                  ("exit", "codeteam-zit-zone%2Fa.lock")], id="held"),
    pytest.param("", False, "ValueError", "^a zone name is required$", [], id="empty-zone"),
])
def test_zit_try_lock(load_share, tmp_path, zone, acquired, error, message, expected):
    jj = load_share("codeteam_jj.py")
    events = []

    @contextmanager
    def lock(path):
        events.append(("enter", path))
        try:
            yield acquired
        finally:
            events.append(("exit", path))

    if zone:
        (tmp_path / ".jj").mkdir()
    with pytest.raises(getattr(jj, error) if error == "JjError" else ValueError, match=message) if error else nullcontext():
        with jj.zit_try_lock(tmp_path, zone, lock=lock):
            events.append(("body", None))
    assert events == [(event, tmp_path / ".jj" / path if path else None) for event, path in expected]
