import pytest

from codeteam_batch_name import batch_name


@pytest.mark.parametrize("cause, expected", [
    pytest.param("the check could not run: cctao is not on PATH nor in /Users/x/.local/bin",
                 "compile batch (the check could not run: cctao is not on PATH nor in /Users/x/.local/bin)", id="tm-missing"),
])
def test_batch_name(cause, expected):
    assert batch_name(cause) == expected
