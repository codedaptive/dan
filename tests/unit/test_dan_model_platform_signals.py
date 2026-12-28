# codechi:test zut
import signal

import pytest

from dan.model.platform_signals import platform_signals


@pytest.mark.parametrize("names,expected", [
    ((), []),
    (("SIG_TEST_FIRST", "SIG_TEST_SECOND"), [101, 102]),
    (("SIG_TEST_SECOND", "SIG_TEST_MISSING", "SIG_TEST_FIRST", "SIG_TEST_SECOND"), [102, 101, 102]),
    (("SIG_TEST_MISSING",), []),
])
def test_platform_signals(monkeypatch, names, expected):
    monkeypatch.setattr(signal, "SIG_TEST_FIRST", 101, raising=False)
    monkeypatch.setattr(signal, "SIG_TEST_SECOND", 102, raising=False)
    monkeypatch.delattr(signal, "SIG_TEST_MISSING", raising=False)
    assert platform_signals(*names) == expected
