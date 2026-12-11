"""The public non-blocking ZIT lock contract."""

from contextlib import contextmanager, nullcontext

import pytest


@pytest.mark.parametrize("acquired,expected", [
    pytest.param(True, [("enter", "codeteam-zit-zone%2Fa.lock"), ("body", None),
                        ("exit", "codeteam-zit-zone%2Fa.lock")], id="free"),
    pytest.param(False, [("enter", "codeteam-zit-zone%2Fa.lock"),
                         ("exit", "codeteam-zit-zone%2Fa.lock")], id="held"),
])
def test_zit_try_lock(load_share, tmp_path, acquired, expected):
    jj = load_share("codeteam_jj.py")
    events = []

    @contextmanager
    def lock(path):
        events.append(("enter", path))
        try:
            yield acquired
        finally:
            events.append(("exit", path))

    (tmp_path / ".git").mkdir()
    with nullcontext() if acquired else pytest.raises(jj.JjError):
        with jj.zit_try_lock(tmp_path, "zone/a", lock=lock):
            events.append(("body", None))
    assert events == [(event, tmp_path / ".git" / path if path else None) for event, path in expected]
