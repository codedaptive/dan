import pytest

from codeteam_batch_name import batch_name


@pytest.mark.parametrize("cause, expected", [
    pytest.param("the check could not run: tm is not on PATH",
                 "compile batch (the check could not run: tm is not on PATH)", id="tm-missing"),
])
def test_batch_name(cause, expected):
    assert batch_name(cause) == expected
