# codechi:test zit
import json
from unittest.mock import Mock

import pytest

from dan.fakes.team import RequestTeam
from dan.landing.land_files import MOVES_FILE
from dan.landing.moves import publish, records, retry
from dan.landing.moves.retry import retry_zone_moves
from dan.landing.moves.worktree import refused_key
from dan.model.history import ZoneMove
from dan.model.process import Result
from dan.paths.landing import PUBLISHED_FILE
from dan.testing.landing_folders import folder_case
from tests.unit.landing_cases import landing_case  # noqa: F401


@pytest.mark.parametrize(
    "zone, published, refused",
    [("docs:docs-question-35", None, False), ("app", "zone/app", False),
     ("docs:docs-question-35", None, True)],
    ids=["docs", "code", "unnamed-refusals-owed"],
)
def test_retry_after_publish_moves(zone, published, refused):
    ports = folder_case()
    team = RequestTeam(ports)
    team.m = {"base": "trunk", "land": {"v55": True}}
    team.zones = {"app": [], "web": []}
    value = (f"refused@{refused_key(ports, team, None)}: squash is on origin"
             if refused else "failed-after-publish")
    ports.files.write_text(team.dir / MOVES_FILE, json.dumps(dict.fromkeys(["app", "web", "orc"], value)))
    rows = ([{"zone": z, "commit": "commit", "landed": "landed", "change_id": z}
             for z in ("app", "web", "orc")] if refused else [])
    rows.append({"time": "now", "commit": "commit", "change_id": "change", "zone": zone, "landed": "landed"})
    ports.files.write_text(team.dir / PUBLISHED_FILE, "".join(json.dumps(row) + "\n" for row in rows))
    ports.history.squash_out = Mock(return_value=None)
    ports.history.codeteam_ccwuji = Mock(return_value={})
    ports.history.move_zones = Mock(side_effect=lambda repo, base, folders, **kwargs: {
        key: ZoneMove("moved", {}, None, None, None) for key in folders
    })
    ports.proc.programs["git"] = lambda request: (0, Result(0 if request.argv[1] == "rev-parse" else 1))

    retry_zone_moves(ports, team)

    calls = ports.history.move_zones.call_args_list
    assert {key for call in calls for key in call.args[2]} == {"zone/app", "zone/web", "zone/orc"}
    if refused:
        assert [(set(call.args[2]), call.kwargs["published"]) for call in calls if call.args[2]] == [
            ({"zone/app"}, "zone/app"), ({"zone/web"}, "zone/web"), ({"zone/orc"}, "zone/orc")
        ]
    else:
        assert {call.kwargs["published"] for call in calls} == {published}


def test_batch_publish_moves_members_after_intervening_retry(landing_case):
    ports, team = landing_case
    team.v55 = True
    team.m = {"base": "trunk", "land": {"v55": True}}
    team.zones = {"app": [], "web": [], "ops": []}
    path = team.dir / PUBLISHED_FILE
    members = ("app", "web", "ops")
    rows = [{"zone": z, "commit": "old", "landed": "old", "change_id": z} for z in members]
    rows.append({"zone": "docs:r1", "commit": "docs", "change_id": "docs"})
    ports.files.write_text(path, "".join(json.dumps(row) + "\n" for row in rows))
    ports.history.squash_out = Mock(return_value=None)
    ports.history.codeteam_ccwuji = Mock(return_value={})

    def git(request):
        if request.argv[1] == "rev-parse":
            return 0, Result(0 if request.argv[-1] in {f"refs/heads/zone/{z}" for z in members} else 1)
        return 0, Result(0 if request.argv[1] == "log" or request.argv[-2] == "old" else 1)

    def move(repo, base, folders, **kwargs):
        return {key: ZoneMove("moved", {}, None, None, None) if key == kwargs["published"]
                else ZoneMove("refused", {}, None, None, "squash is on origin: --move replays only after a hotfix")
                for key in folders}

    ports.proc.programs["git"] = git
    ports.history.move_zones = Mock(side_effect=move)
    records.mark_published_moves(ports, team, list(members))
    retry.retry_zone_moves(ports, team)
    assert [(set(call.args[2]), call.kwargs["published"]) for call in ports.history.move_zones.call_args_list] == [
        ({"zone/app", "zone/web", "zone/ops"}, None)
    ]
    rows.extend({"zone": z, "commit": "new", "landed": "new", "change_id": z + "-new"} for z in members)
    ports.files.write_text(path, "".join(json.dumps(row) + "\n" for row in rows))
    ports.history.move_zones.reset_mock()
    publish.move_published_zones(ports, team, "app", "new", "land")
    assert {(frozenset(call.args[2]), call.kwargs["published"]) for call in ports.history.move_zones.call_args_list} == {
        (frozenset({"zone/app"}), "zone/app"), (frozenset({"zone/web"}), "zone/web"),
        (frozenset({"zone/ops"}), "zone/ops")
    }
    assert not ({"app", "web", "ops"} & records.moves_record(ports, team.dir / MOVES_FILE).keys())
