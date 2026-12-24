# codechi:test zit
import json
from contextlib import ExitStack, nullcontext
from unittest.mock import Mock
from urllib.parse import quote

import pytest

from dan.fakes.team import RequestTeam
from dan.landing.land_files import MOVES_FILE
from dan.landing.moves.publish import move_published_zones
from dan.model.history import ZIT_LOCK_PREFIX, ZoneMove
from dan.model.process import Result
from dan.testing.landing_folders import folder_case


@pytest.mark.parametrize(
    "moves, expected",
    [
        pytest.param(
            {"zone/web": ZoneMove("failed", {}, None, None, "boom"),
             "zone/orc": ZoneMove("moved", {}, None, None, None)},
            {"web": "published: failed-after-publish", "orc": "pending"},
            id="one-zone-step-raises",
        ),
        pytest.param(
            {"zone/orc": ZoneMove("moved", {}, None, None, None),
             "zone/web": ZoneMove("moved", {}, None, None, None)},
            {"web": "published: pending", "orc": "pending"},
            id="sibling-not-reached",
        ),
    ],
)
def test_move_published_zones_post_move_raise(moves, expected):
    ports = folder_case()
    team = RequestTeam(ports)
    team.m = {"base": "trunk", "land": {"v55": True}}
    team.zones = {"web": []}
    ports.files.ensure_folder(team.root / "zwt" / "orc")
    ports.history.squash_out = Mock(return_value=None)
    ports.history.ZIT_LOCK_PREFIX = ZIT_LOCK_PREFIX
    ports.history._try_exclusive = lambda path: nullcontext(True)
    ports.try_exclusive = lambda path: nullcontext(True)
    ports.history.zit_lock = Mock(return_value=nullcontext())
    ports.history.widen_folder = Mock(side_effect=OSError("disk"))
    ports.proc.programs["git"] = lambda request: (0, Result(0 if request.argv[1] == "rev-parse" else 1))

    def move(repo, base, folders, **kwargs):
        with ExitStack() as stack:
            for key in folders:
                name = f"{ZIT_LOCK_PREFIX}{quote(key, safe='')}.lock"
                stack.enter_context(kwargs["try_lock"](team.repo / name))
            return moves

    ports.history.move_zones = Mock(side_effect=move)
    with pytest.raises(SystemExit) as error:
        move_published_zones(ports, team, "web", "C1", "land")

    assert error.value.code == 1
    ports.history.widen_folder.assert_called_once_with(team.root / "zwt" / "orc", ["."], wait=False)
    assert json.loads(ports.files.read_text(team.dir / MOVES_FILE)) == expected
