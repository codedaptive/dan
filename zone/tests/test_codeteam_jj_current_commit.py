# codechi:test rit
import pytest


@pytest.mark.parametrize("revision", ["", "zone/cli", "ytq/0"])
def test_rejects_non_ids_without_a_call(flow, revision, tmp_path, monkeypatch):
    monkeypatch.setattr(flow, "resolve_revision", pytest.fail)
    with pytest.raises(ValueError):
        flow.current_commit(tmp_path, revision)
