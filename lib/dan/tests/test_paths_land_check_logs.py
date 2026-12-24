# codechi:test zut
import pytest

from dan.paths.land_check_logs import land_check_logs


@pytest.mark.parametrize("root,host,expected", [
    pytest.param("~/devlop/team-dan", None, "~/devlop/team-dan/creator/land-check-logs", id="local-tilde"),
    pytest.param("/Users/bob/devlop/team-dan/", None, "~/devlop/team-dan/creator/land-check-logs", id="local-absolute"),
    pytest.param("~/devlop/team-dan", "val", "val:~/devlop/team-dan/creator/land-check-logs", id="remote"),
])
def test_land_check_logs(root, host, expected):
    assert land_check_logs(root, "/Users/bob", host) == expected


@pytest.mark.parametrize("root", [
    pytest.param("~", id="tilde-home"),
    pytest.param("/Users/bob", id="absolute-home"),
    pytest.param("~/devlop", id="tilde-devlop"),
    pytest.param("/Users/bob/devlop/", id="absolute-devlop"),
    pytest.param("/", id="root"),
    pytest.param("", id="empty"),
])
def test_land_check_logs_refuses_root(root):
    with pytest.raises(ValueError):
        land_check_logs(root, "/Users/bob")
