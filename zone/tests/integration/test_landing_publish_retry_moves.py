# codechi:test zit
import json
from unittest.mock import Mock

import pytest

from dan.fakes.team import RequestTeam
from dan.landing.land_files import MOVES_FILE
from dan.landing.moves.retry import retry_zone_moves
from dan.model.history import ZoneMove
from dan.model.process import Result
from dan.paths.landing import PUBLISHED_FILE
from dan.testing.landing_folders import folder_case


@pytest.mark.parametrize(
    "zone, published",
    [("docs:docs-question-35", None), ("app", "zone/app")],
    ids=["docs", "code"],
)
def test_retry_after_publish_moves(zone, published):
    ports = folder_case()
    team = RequestTeam(ports)
    team.m = {"base": "trunk", "land": {"v55": True}}
    team.zones = {"app": [], "web": []}
    ports.files.write_text(team.dir / MOVES_FILE, json.dumps({
        "app": "failed-after-publish", "web": "failed-after-publish", "orc": "failed-after-publish"
    }))
    ports.files.write_text(team.dir / PUBLISHED_FILE, json.dumps({
        "time": "now", "commit": "commit", "change_id": "change", "zone": zone, "landed": "landed"
    }) + "\n")
    ports.history.squash_out = Mock(return_value=None)
    ports.history.codeteam_ccwuji = Mock(return_value={})
    ports.history.move_zones = Mock(side_effect=lambda repo, base, folders, **kwargs: {
        key: ZoneMove("moved", {}, None, None, None) for key in folders
    })
    ports.proc.programs["git"] = lambda request: (0, Result(0 if request.argv[1] == "rev-parse" else 1))

    retry_zone_moves(ports, team)

    calls = ports.history.move_zones.call_args_list
    assert {key for call in calls for key in call.args[2]} == {"zone/app", "zone/web", "zone/orc"}
    assert {call.kwargs["published"] for call in calls} == {published}
