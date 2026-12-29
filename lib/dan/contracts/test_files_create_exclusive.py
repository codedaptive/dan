# codechi:test zit
import pytest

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
