# codechi:test zit
import errno

import pytest

from dan.model.errors import FileError


@pytest.mark.parametrize(
    "operation",
    [
        pytest.param("read_bytes", id="read_bytes"),
        pytest.param("read_text", id="read_text"),
        pytest.param("read_manifest", id="read_manifest"),
        pytest.param("info", id="info"),
        pytest.param("list_folder", id="list_folder"),
        pytest.param("entries", id="entries"),
        pytest.param("remove", id="remove"),
        pytest.param("remove_tree", id="remove_tree"),
    ],
)
def test_missing_relative(files, tmp_path, monkeypatch, operation):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(FileError) as caught:
        getattr(files, operation)("missing-record")
    assert caught.value.errno == errno.ENOENT
    assert caught.value.filename == "missing-record"
    assert caught.value.__cause__.filename == "missing-record"
