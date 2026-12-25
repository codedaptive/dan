# codechi:test zut
import pytest

from dan.hooks.zone_guard.takes_no_value import takes_no_value


@pytest.mark.parametrize("cmd,option,expected", [
    pytest.param("docker", "--publish-all", True, id="docker-publish-all"),
    pytest.param("docker", "-q", True, id="docker-quiet"),
    pytest.param("podman", "-eFOO", True, id="podman-attached-env"),
    pytest.param("docker", "-uroot", True, id="docker-attached-user"),
    pytest.param("docker", "-ituroot", True, id="docker-cluster-attached-user"),
    pytest.param("docker", "-u", False, id="docker-user-separate"),
    pytest.param("docker", "-iu", False, id="docker-cluster-user-separate"),
    pytest.param("docker", "-P", True, id="docker-publish-all-short"),
    pytest.param("docker", "--name", False, id="docker-name"),
    pytest.param("docker", "--name=x", True, id="docker-name-equals"),
    pytest.param("podman", "-l", False, id="podman-lower-l"),
    pytest.param("podman", "--latest", True, id="podman-latest"),
    pytest.param("parallel", "--link", True, id="parallel-link"),
    pytest.param("parallel", "--citation", True, id="parallel-citation"),
    pytest.param("parallel", "-h", True, id="parallel-help"),
    pytest.param("parallel", "-V", True, id="parallel-version"),
    pytest.param("parallel", "--jobs", False, id="parallel-jobs"),
    pytest.param("unknown", "--quiet", False, id="unknown-command"),
])
def test_takes_no_value(cmd, option, expected):
    assert takes_no_value(cmd, option) is expected
