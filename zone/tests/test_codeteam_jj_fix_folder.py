# codechi:test zit
import pytest
from dan.model.errors import JjError


@pytest.mark.parametrize("existing", [True, False], ids=["existing", "bad-revision"])
def test_fix_folder_refused_before_add(flow, tmp_path, monkeypatch, existing):
    change = "ytqvnlltkqmxrxyzwyknqvltkmxryzqw"
    parent = tmp_path / "guard"
    folder = parent / "fix-ytqvnlltkqmx"
    if existing:
        flow.files.ensure_folder(folder)
        monkeypatch.setattr(flow, "current_commit", lambda *args: (change, "b" * 40))
    monkeypatch.setattr(flow, "squash_by_change", pytest.fail)
    monkeypatch.setattr(flow, "add_request_folder", pytest.fail)
    with pytest.raises(JjError if existing else ValueError) as caught:
        flow.fix_folder(tmp_path, parent, "bbbbbbbb" if existing else "bad-id", ["zone/src", "Makefile"])
    assert (str(folder) if existing else "bad-id") in str(caught.value)
