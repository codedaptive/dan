# codechi:test zit
"""Overlapping test-one invocations cannot clean up each other's roots."""
from dan.zone.lane_run_tmpdir import lane_run_tmpdir


def test_independent_tmpdirs(zone_ports, tmp_path):
    env = {"TMPDIR": str(tmp_path)}
    with lane_run_tmpdir(env, ports=zone_ports) as first:
        with lane_run_tmpdir(env, ports=zone_ports) as second:
            assert first != second
            assert zone_ports.files.info(second["TMPDIR"]).is_dir
        assert not zone_ports.files.exists(second["TMPDIR"])
        assert zone_ports.files.info(first["TMPDIR"]).is_dir
    assert not zone_ports.files.exists(first["TMPDIR"])
