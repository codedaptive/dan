# codechi:test zut
import pytest
from dan.zone.run_hung import run_hung


@pytest.mark.parametrize("held,age,content,expected", [
    pytest.param(False, None, -100, None, id="not-held"),
    pytest.param(True, 5, -10, None, id="fresh-beat"),
    pytest.param(True, 100, -10, "last beat 100 s ago", id="stale-beat"),
    pytest.param(True, None, -100, "no beat", id="old-take"),
    pytest.param(True, None, -10, None, id="fresh-take"),
    pytest.param(True, None, "", None, id="empty"),
    pytest.param(True, None, "abc\n", None, id="garbage"),
    pytest.param(True, None, "-inf\n", None, id="minus-inf"),
    pytest.param(True, None, b"\xff\n", None, id="not-utf8"),
    pytest.param(True, 5, -100, None, id="beat-present-old-take"),
])
def test_run_hung(zone_ports, held, age, content, expected):
    p = zone_ports
    q = p.queue
    p.files.ensure_folder(q)
    if isinstance(content, int):
        taken = p.clock.now() + content
        content = f"{repr(taken)}\n"
    p.files.write_atomic(q / ".runner.lock", content)
    old_ns = int((p.clock.now() - 100) * 1e9)
    p.files.set_times_ns(q / ".runner.lock", old_ns, old_ns)
    assert run_hung(q, held, age, 60, ports=p) == expected
