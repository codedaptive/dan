# codechi:test zut
from copy import deepcopy

import pytest


@pytest.mark.parametrize("team,chosen,all_lanes,expected", [
    pytest.param({"lanes": {}}, {"app": {"path": "pkg/app"}}, False,
                 {"lanes": {"app": {"path": "pkg/app"}}, "lane_subset": ["app"]}, id="subset"),
    pytest.param({"lanes": {}}, {"app": {"path": "pkg/app"}}, True,
                 {"lanes": {"app": {"path": "pkg/app"}}}, id="all"),
    pytest.param({"lanes": {}, "lane_subset": ["old"]}, {"app": {"path": "pkg/app"}}, True,
                 {"lanes": {"app": {"path": "pkg/app"}}}, id="all-clears-subset"),
    pytest.param({"lanes": {}, "lane_subset": ["old"]}, {}, False,
                 {"lanes": {}}, id="empty-clears-subset"),
])
def test_record_lanes(team, chosen, all_lanes, expected):
    from dan.runtime.init.record_lanes import record_lanes

    team = deepcopy(team)
    record_lanes(team, chosen, all_lanes)
    assert team == expected
