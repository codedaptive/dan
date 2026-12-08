"""Join's handling of test records and ccjin teams under ccwuji."""
import importlib
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


cl = importlib.import_module("land-v55-setup").load_entry("cl_ccwuji_join_unit")


def test_untrack_test_records_ccwuji(tmp_path, monkeypatch):
    record = tmp_path / ".test-record-unit.json"
    record.write_text('word\n')
    calls = Mock(return_value=SimpleNamespace(stdout=""))
    monkeypatch.setattr(cl.codeteam_jj, "history", Mock(return_value="ccwuji"))
    monkeypatch.setattr(cl.codeteam_jj, "_jj", calls)

    result = cl.untrack_test_records({"tree": str(tmp_path)}, tmp_path / "config")

    assert result is None
    assert calls.call_args_list == []
    assert record.read_text() == 'word\n'


@pytest.mark.parametrize("root_files, refuses", [
    ([], False), (["jin.toml"], True),
], ids=["no-ccjin", "ccjin"])
def test_carry_receipts_ccwuji(tmp_path, monkeypatch, capsys, root_files, refuses):
    team = SimpleNamespace(c=lambda key, default: root_files)
    calls = Mock(return_value=SimpleNamespace(stdout=""))
    monkeypatch.setattr(cl.codeteam_jj, "history", Mock(return_value="ccwuji"))
    monkeypatch.setattr(cl.codeteam_jj, "_jj", calls)
    code = 0
    try:
        cl.carry_receipts(team, {"tree": str(tmp_path)}, tmp_path / "config")
    except SystemExit as exc:
        code = exc.code

    stderr = capsys.readouterr().err.splitlines()
    if refuses:
        assert code != 0
        assert len(stderr) == 1 and "ccjin" in stderr[0]
    else:
        assert code == 0
        assert stderr == []
    assert calls.call_args_list == []


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
