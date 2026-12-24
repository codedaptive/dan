# codechi:test zut
import json

import pytest

from dan.paths.env_name import env_name
from dan.zone.ensure_runner import ensure_runner


@pytest.mark.parametrize("state,expected", [
    pytest.param("numeric", None, id="numeric-beat"),
    pytest.param('{"beat": true}', "the runner is not alive", id="bool-beat"),
    pytest.param('{"beat": Infinity}', "the runner is not alive", id="infinite-beat"),
    pytest.param('{"beat": NaN}', "the runner is not alive", id="nan-beat"),
    pytest.param(None, "the runner is not alive", id="missing-state"),
])
def test_ensure_runner(zone_ports, state, expected):
    p = zone_ports
    q = p.queue
    p.files.ensure_folder(q)
    p.files.write_text(q / ".runner.lock", "")
    p.env[env_name("CODETEAM_BUILDQ_STALE")] = "1e15"
    p.env[env_name("CODETEAM_BUILDQ_START_WAIT")] = "0"
    if state == "numeric":
        state = json.dumps({"beat": p.clock.now() - 5})
    if state is not None:
        p.files.write_text(q.parent / "queue-runner.json", state)
    token = p.files.lock(q / ".runner.lock", timeout=0)
    assert token is not None
    try:
        assert ensure_runner(q, ports=p) == expected
    finally:
        p.files.unlock(token)
