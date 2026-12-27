# codechi:test zut
import pytest

from dan.buildq.job_claim_marker import JobClaimMarker
from dan.model.job_claim import JobClaim


@pytest.mark.parametrize("action,initial,expected", [
    pytest.param("path", None, None, id="path-beside-job"),
    pytest.param("claim", None, None, id="claim-wins-then-loses"),
    pytest.param("read", None, "absent", id="read-absent"),
    pytest.param("read", True, None, id="read-unreadable"),
    pytest.param("read", '{"host": "hosta", "pid": 4242, "time": 1800000000.0}\n',
                 JobClaim(4242, "hosta", 1800000000.0), id="read-claim"),
    pytest.param("read", "", None, id="read-empty"),
    pytest.param("read", "garbage", None, id="read-garbage"),
    pytest.param("read", b"\xff", None, id="read-invalid-utf8"),
    pytest.param("remove", "garbage", None, id="remove-present"),
    pytest.param("remove", None, None, id="remove-absent"),
])
def test_job_claim_marker(ports, action, initial, expected):
    q = ports.home / "queue"
    ports.files.ensure_folder(q)
    marker = JobClaimMarker(ports.files, q)
    path = q / "ticket.claim"
    if initial is True:
        ports.files.ensure_folder(path)
    elif initial is not None:
        ports.files.write(path, initial)
    if action == "path":
        assert marker.path("ticket") == path
    elif action == "claim":
        assert marker.claim("ticket", JobClaim(4242, "hosta", 1800000000.0)) is True
        assert marker.claim("ticket", JobClaim(9999, "hostb", 1800000001.0)) is False
        assert ports.files.read_text(path) == '{"host": "hosta", "pid": 4242, "time": 1800000000.0}\n'
    elif action == "read":
        assert marker.read("ticket") == expected
    else:
        assert marker.remove("ticket") is None
        assert marker.read("ticket") == "absent"
