# codechi:test zut
import pytest

from dan.review.findings import validation_log


@pytest.mark.parametrize("args, expected", [
    (({"local": True}, "abc", "~/devlop/team-dan/creator/land-check-logs",
      lambda path: path == "~/devlop/team-dan/creator/land-check-logs/abc.log"),
     "~/devlop/team-dan/creator/land-check-logs/abc.log"),
    (({"host": "val"}, "abc", "~/devlop/team-dan/creator/land-check-logs",
      lambda path: path == "~/devlop/team-dan/creator/land-check-logs/abc.log"),
     "val:~/devlop/team-dan/creator/land-check-logs/abc.log"),
    (({"local": True}, "abc", "~/devlop/team-dan/creator/land-check-logs", lambda path: False),
     "~/land-check-logs/abc.log"),
    (({"host": "val"}, "abc", "~/devlop/team-dan/creator/land-check-logs", lambda path: False),
     "val:~/land-check-logs/abc.log"),
    (({"local": True}, "abc"), "~/land-check-logs/abc.log"),
    (({"host": "val"}, "abc"), "val:~/land-check-logs/abc.log"),
], ids=["local-new", "remote-new", "local-fallback", "remote-fallback", "local-two-args", "remote-two-args"])
def test_validation_log(args, expected):
    assert validation_log(*args) == expected
