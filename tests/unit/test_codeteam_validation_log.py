import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_validation_log import validation_log


@pytest.mark.parametrize("config, expected", [
    ({"local": True}, "~/land-check-logs/abc.log"),
    ({"host": "val"}, "val:~/land-check-logs/abc.log"),
], ids=["local", "remote"])
def test_validation_log(config, expected):
    assert validation_log(config, "abc") == expected
