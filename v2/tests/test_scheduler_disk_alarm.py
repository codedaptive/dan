# codechi:test zut
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.scheduler.runtime import Runtime


@pytest.mark.parametrize("readings, times, counts, creator", [
    pytest.param([110, 50], [0, 60], [0, 1], True, id="goes-under"),
    pytest.param([50, 40], [0, 60], [1, 1], True, id="stays-under"),
    pytest.param([50, 110, 50], [0, 60, 3660], [1, 1, 1], True, id="under-over-under-within-2h"),
    pytest.param([50, 110, 110, 50], [0, 60, 3660, 3720], [1, 1, 1, 1], True, id="under-over-1h-then-under"),
    pytest.param([50, 110, 110, 50], [0, 60, 7260, 7320], [1, 1, 1, 2], True, id="under-over-2h-then-under"),
    pytest.param([50, None, 40], [0, 60, 120], [1, 1, 1], True, id="none-keeps-state"),
    pytest.param([100e9 / 2**30], [0], [0], True, id="exactly-100"),
    pytest.param([50], [0], [1], False, id="no-creator-sender"),
])
def test_disk_alarm(readings, times, counts, creator):
    line = "DISK LOW: 54 GB free for /vol/team, under 100 GB"
    team = SimpleNamespace(data=SimpleNamespace(root=Path("/vol/team")), product="dan")
    rt = SimpleNamespace(team=team, ports=SimpleNamespace(disk_free_gib=Mock(side_effect=readings)),
                         herdr=Mock(), log=Mock(), store=Mock(), creator_sender=Mock() if creator else None)
    st = {}
    for at, count in zip(times, counts):
        Runtime.disk_watch(rt, st, 1000 + at)
        assert [c.args[1] for c in rt.herdr.notify.call_args_list] == [line] * count
        assert [c.args[0] for c in rt.log.call_args_list if c.args[0].startswith("DISK LOW:")] == [line] * count
        if creator:
            assert len(rt.creator_sender.call_args_list) == count
            for c in rt.creator_sender.call_args_list:
                assert c.args[0] is team
                assert c.args[1].sender == "codeteam"
                assert c.args[2:] == ("NOTE", "creator", line)
