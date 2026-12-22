# codechi:test zut
import pytest

from dan.contracts.program.test_ccjin import _real_ccjin


def test_real_ccjin_skips_when_path_is_unset(monkeypatch):
    monkeypatch.delenv("PATH", raising=False)
    with pytest.raises(pytest.skip.Exception, match="PATH"):
        _real_ccjin()
