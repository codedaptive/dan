# codechi:test zit
import errno
import os
from pathlib import Path

import pytest

from dan.adapters.files import LocalFiles
from dan.model.errors import FileError
from dan.model.job_claim import JobClaim


@pytest.mark.parametrize(
    "retry, remove_first, result, expected",
    [
        pytest.param(False, False, None, JobClaim(4242, "alpha", 1700000000.5), id="won"),
        pytest.param(True, False, False, JobClaim(4242, "alpha", 1700000000.5), id="lost"),
        pytest.param(True, True, True, JobClaim(5151, "beta", 1700000001.25), id="remove"),
    ],
)
def test_create_exclusive(files, record_folder, retry, remove_first, result, expected):
    marker = record_folder / "claim"
    first = JobClaim(4242, "alpha", 1700000000.5)
    second = JobClaim(5151, "beta", 1700000001.25)
    assert files.create_exclusive(marker, first.format()) is True
    if remove_first:
        files.remove(marker)
    if retry:
        assert files.create_exclusive(marker, second.format()) is result
    assert JobClaim.parse(files.read_text(marker)) == expected
    assert files.read_text(marker) == expected.format()
    assert files.list_folder(record_folder) == ["claim"]


@pytest.mark.parametrize("outcome", ["complete", "refused"])
def test_create_exclusive_links_complete(tmp_path, monkeypatch, outcome):
    path = tmp_path / "claim"
    payload = JobClaim(4242, "alpha", 1700000000.5).format()
    real_link = os.link
    calls = []

    def link(source, destination, *args, **kwargs):
        calls.append((source, destination))
        if outcome == "refused":
            raise OSError(errno.EPERM, "Operation not permitted")
        assert Path(source).parent == tmp_path
        assert Path(source).read_bytes() == payload.encode()
        assert Path(destination) == path
        assert not path.exists()
        return real_link(source, destination, *args, **kwargs)

    monkeypatch.setattr("dan.adapters.files.os.link", link)
    if outcome == "refused":
        with pytest.raises(FileError) as error:
            LocalFiles().create_exclusive(path, payload)
        assert error.value.filename == str(path)
        assert os.listdir(tmp_path) == []
    else:
        assert LocalFiles().create_exclusive(path, payload) is True
        assert len(calls) == 1
        assert path.read_bytes() == payload.encode()
        assert os.listdir(tmp_path) == ["claim"]
