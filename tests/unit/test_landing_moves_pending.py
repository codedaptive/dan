import json
from contextlib import ExitStack, nullcontext
from urllib.parse import quote
from unittest.mock import Mock

import pytest

from dan.landing.land_files import MOVES_FILE
from dan.landing.moves import advance, publish, records, retry
from dan.landing.moves.worktree import refused_key
from dan.model.errors import JjError
from dan.model.history import ZIT_LOCK_PREFIX, ZoneMove
from dan.model.process import Result
from dan.paths.landing import PUBLISHED_FILE


@pytest.fixture
def moves_case(landing_case):
    ports, team = landing_case
    team.m = {"base": "trunk", "land": {"v55": True}}
    team.zones = {"app": [], "web": [], "orc": []}
    ports.history.squash_out = Mock(return_value=None)
    ports.history.codeteam_ccwuji = Mock(return_value={})
    ports.history.ZIT_LOCK_PREFIX = ZIT_LOCK_PREFIX
    ports.history._try_exclusive = lambda path: nullcontext(True)
    ports.proc.programs["git"] = lambda request: (0, Result(0 if request.argv[1] == "rev-parse" else 1))
    return ports, team


def _lock_path(team, key):
    return team.repo / f"{ZIT_LOCK_PREFIX}{quote(key, safe='')}.lock"


@pytest.mark.parametrize("case", ["pending", "running", "failure", "marked-pending", "marked-refused", "unrelated-refused"])
def test_move_zones_onto(moves_case, case):
    ports, team = moves_case
    path = team.dir / MOVES_FILE
    snapshots = []
    if case == "unrelated-refused":
        refusal = f"refused@{refused_key(ports, team, None)}: squash is on origin"
        ports.files.write_text(path, json.dumps({"web": refusal}))
    if case.startswith("marked-"):
        ports.files.write_text(path, json.dumps({"web": "published: pending"}))
        ports.files.write_text(team.dir / PUBLISHED_FILE, json.dumps({
            "zone": "web", "commit": "old", "landed": "old", "change_id": "old"
        }) + "\n")
        ports.proc.programs["git"] = lambda request: (
            0, Result(0 if request.argv[1] == "rev-parse" or request.argv[-2] == "old" else 1)
        )

    def move(repo, base, folders, **kwargs):
        snapshots.append(records.moves_record(ports, path))
        with ExitStack() as stack:
            for key in [kwargs["published"], *(k for k in folders if k != kwargs["published"])]:
                stack.enter_context(kwargs["try_lock"](_lock_path(team, key)))
                snapshots.append(records.moves_record(ports, path))
            return {key: ZoneMove("failed" if case == "failure" else "refused", {}, None, None, "boom")
                    if case in {"failure", "marked-refused"} and key == "zone/web"
                    else ZoneMove("moved", {}, None, None, None) for key in folders}

    ports.history.move_zones = Mock(side_effect=move)
    advance.move_zones_onto(ports, team, "trunk", ["app", "web"], published="app")

    if case == "pending":
        assert snapshots[0] == {"app": "published: pending", "web": "pending"}
    elif case == "running":
        assert snapshots[1]["app"] == "published: running"
        assert snapshots[2]["web"] == "running"
        assert not ports.files.exists(path)
    elif case == "failure":
        assert records.moves_record(ports, path) == {"web": "failed: boom"}
        assert all("failed-after-publish" not in value for snapshot in snapshots for value in snapshot.values())
    elif case == "marked-pending":
        assert snapshots[0]["web"] == "published: pending"
    elif case == "unrelated-refused":
        calls = ports.history.move_zones.call_args_list
        assert all("zone/web" not in call.args[2] for call in calls)
        assert any("zone/app" in call.args[2] and call.kwargs["published"] == "zone/app" for call in calls)
        assert records.moves_record(ports, path)["web"] == refusal
    else:
        assert records.moves_record(ports, path)["web"].startswith("published: refused@")


@pytest.mark.parametrize(
    "case, previous, expected_calls, expected",
    [
        pytest.param(
            "failed", {"app": "published: pending"}, [{"zone/app"}, {"zone/web", "zone/orc"}],
            {"app": "published: failed-after-publish", "web": "published: failed-after-publish", "orc": "pending"},
            id="failed-then-raise",
        ),
        pytest.param(
            "moved", {"app": "published: pending"}, [{"zone/app"}, {"zone/web", "zone/orc"}],
            {"web": "published: failed-after-publish", "orc": "pending"}, id="moved-then-raise",
        ),
        pytest.param(
            "old", {"app": "published: failed-after-publish"}, [],
            {"app": "published: failed-after-publish", "web": "published: pending", "orc": "pending"},
            id="old-failure-before-moves",
        ),
    ],
)
def test_move_published_zones(moves_case, case, previous, expected_calls, expected):
    ports, team = moves_case
    path = team.dir / MOVES_FILE
    if previous:
        ports.files.write_text(path, json.dumps(previous))
    calls = []

    def move(repo, base, folders, **kwargs):
        calls.append(set(folders))
        with ExitStack() as stack:
            key = kwargs["published"]
            stack.enter_context(kwargs["try_lock"](_lock_path(team, key)))
            if key == "zone/web":
                raise JjError("lost")
            return {key: ZoneMove("moved", {}, None, None, None) if case == "moved"
                    else ZoneMove("failed", {}, None, None, "boom")}

    if case == "old":
        ports.history.squash_out = Mock(side_effect=JjError("lost"))
    ports.history.move_zones = Mock(side_effect=move)
    with pytest.raises(SystemExit) as error:
        publish.move_published_zones(ports, team, "web", "C1", "land")
    assert error.value.code == 1
    assert calls == expected_calls
    assert records.moves_record(ports, path) == expected


def test_retry_zone_moves(moves_case):
    ports, team = moves_case
    path = team.dir / MOVES_FILE

    def crash(repo, base, folders, **kwargs):
        with ExitStack() as stack:
            stack.enter_context(kwargs["try_lock"](_lock_path(team, "zone/web")))
            raise KeyboardInterrupt

    ports.history.move_zones = Mock(side_effect=crash)
    with pytest.raises(KeyboardInterrupt):
        advance.move_zones_onto(ports, team, "trunk", ["web"])
    assert records.moves_record(ports, path) == {"web": "running"}

    def move(repo, base, folders, **kwargs):
        with ExitStack() as stack:
            for key in folders:
                stack.enter_context(kwargs["try_lock"](_lock_path(team, key)))
            return {key: ZoneMove("moved", {}, None, None, None) for key in folders}

    ports.history.move_zones = Mock(side_effect=move)
    retry.retry_zone_moves(ports, team)
    assert set(ports.history.move_zones.call_args.args[2]) == {"zone/web"}
    assert not ports.files.exists(path)


@pytest.mark.parametrize(
    "previous, expected",
    [({}, {"app": "published: pending", "web": "published: pending"}),
     ({"app": "published: running"}, {"app": "published: running", "web": "published: pending"})],
    ids=["empty", "already-marked"],
)
def test_mark_published_moves(moves_case, previous, expected):
    ports, team = moves_case
    path = team.dir / MOVES_FILE
    if previous:
        ports.files.write_text(path, json.dumps(previous))
    records.mark_published_moves(ports, team, ["app", "web"])
    assert records.moves_record(ports, path) == expected
