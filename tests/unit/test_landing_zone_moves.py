import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.landing.land_files import MOVES_FILE, PUBLISHED_MARK
from dan.landing.moves import advance as moves_advance, publish, retry
from dan.landing.moves.worktree import refused_key
from dan.model.errors import JjError
from dan.model.history import ZoneMove
from dan.model.process import Result
from dan.paths.landing import PUBLISHED_FILE
from dan.program.landing_commands import commands


@pytest.mark.parametrize(
    "session, app_status, previous, app_line",
    [
        ("creator", "moved", None, "zone-moves: zone/app: moved"),
        ("orc", "moved", None, "zone-moves: zone/app: moved"),
        ("Orc-Dan", "moved", None, "zone-moves: zone/app: moved"),
        ("creator", "conflicted", None, "zone-moves: zone/app: paused: b/file"),
        ("creator", "at base", None, "zone-moves: zone/app: at base"),
        ("creator", "at base", '{"app": "later"}', "zone-moves: zone/app: moved"),
        ("creator", "settled", None, "zone-moves: zone/app: later"),
    ],
    ids=["creator", "orc", "orchestrator", "paused", "at-base", "at-base-recorded", "settled"],
)
def test_zone_moves(landing_case, capsys, session, app_status, previous, app_line):
    ports, team = landing_case
    team.m = {"base": "trunk", "land": {"orchestrator": "Orc-Dan"}}
    team.zones = {"web": [], "app": []}
    if previous is not None:
        ports.files.write_text(team.dir / MOVES_FILE, previous)
    ports.env["CODETEAM_SESSION"] = session
    ports.session = ports.env.get("CODETEAM_SESSION")
    ports.output = print
    ports.history.squash_out = Mock(return_value=None)
    ports.history.codeteam_ccwuji = Mock(return_value={})

    def git(request):
        if request.argv[1] == "rev-parse":
            return 0, Result(0)
        if request.argv[1] == "log":
            return 0, Result(0, b"")
        assert request.argv[1:4] == ("merge-base", "--is-ancestor", "trunk")
        at_base = request.argv[-1] == "refs/heads/zone/orc" or (
            app_status == "at base" and request.argv[-1] == "refs/heads/zone/app"
        )
        return 0, Result(0 if at_base else 1)

    ports.proc.programs["git"] = git
    moves = {
        "zone/app": ZoneMove(
            app_status, {"commit": ["b/file"]} if app_status == "conflicted" else {}, None, None, None
        ),
        "zone/web": ZoneMove("moved", {}, None, None, None),
    }
    ports.history.move_zones = Mock(side_effect=lambda repo, base, folders, **kwargs: {k: moves[k] for k in folders})

    commands(ports)["zone-moves"](team, SimpleNamespace())

    lines = [line for line in capsys.readouterr().out.splitlines() if line.startswith("zone-moves: ")]
    assert lines == [app_line, "zone-moves: zone/orc: at base", "zone-moves: zone/web: moved"]
    args, kwargs = ports.history.move_zones.call_args
    assert args[:2] == (team.repo, "trunk")
    assert set(args[2]) == ({"zone/web"} if app_status == "at base" else {"zone/app", "zone/web"})
    assert kwargs["published"] is None
    if app_status == "conflicted":
        assert any(to == "Coord-app" and kind == "REQUEST" and "b/file" in text
                   for to, kind, text in team.notifications)


@pytest.mark.parametrize(
    "statuses, expected_notes, expected_record",
    [
        pytest.param(["later", "later"], 1, None, id="busy-twice"),
        pytest.param(["conflicted", "later"], 0, "conflicted", id="paused-then-busy"),
        pytest.param(["later", "conflicted", "later"], 1, None, id="busy-paused-busy"),
        pytest.param(["later", "failed"], 2, None, id="busy-then-failed"),
    ],
)
def test_move_zones_notes_across_passes(landing_case, statuses, expected_notes, expected_record):
    ports, team = landing_case
    team.m = {"base": "trunk", "land": {"orchestrator": "Orc-Dan"}}
    team.zones = {"app": []}
    ports.history.squash_out = Mock(return_value=None)
    ports.history.codeteam_ccwuji = Mock(return_value={})
    ports.proc.programs["git"] = lambda request: (0, Result(0 if request.argv[1] == "rev-parse" else 1))
    ports.history.move_zones = Mock(side_effect=[
        {"zone/app": ZoneMove(status, {"commit": ["b/file"]} if status == "conflicted" else {},
                              None, None, "offline" if status == "failed" else None)}
        for status in statuses
    ])

    for _ in statuses:
        moves_advance.move_zones_onto(ports, team, "trunk", ["app"])

    assert len([1 for to, kind, _ in team.notifications if to == "Orc-Dan" and kind == "NOTE"]) == expected_notes
    if expected_record is not None:
        assert json.loads(ports.files.read_text(team.dir / MOVES_FILE))["app"] == expected_record


@pytest.mark.parametrize(
    "rows, on_branch, mark, published, logs, squash_owed, expected",
    [
        pytest.param([("app", "L1")], set(), False, None, {}, set(),
                     [({"zone/app"}, "zone/app"), ({"zone/web", "zone/ops"}, None)], id="row-not-moved"),
        pytest.param([("app", "L1")], set(), "refused", None, {}, set(),
                     [({"zone/app"}, "zone/app"), ({"zone/ops"}, None)], id="unnamed-refusals"),
        pytest.param([("docs:r1", "D1")], set(), "unrelated-refused", None, {}, set(),
                     [({"zone/app", "zone/ops"}, None)], id="ordinary-backoff-and-replay"),
        pytest.param([("app", "L1")], {"L1"}, False, None, {}, set(),
                     [({"zone/app", "zone/web", "zone/ops"}, None)], id="row-moved"),
        pytest.param([("app", "L1"), ("web", "L2")], set(), False, None, {}, set(),
                     [({"zone/app"}, "zone/app"), ({"zone/web"}, "zone/web"), ({"zone/ops"}, None)],
                     id="two-published-one-not"),
        pytest.param([("app", "L1"), ("web", "L2")], set(), False, "web", {}, set(),
                     [({"zone/app"}, "zone/app"), ({"zone/web", "zone/ops"}, "zone/web")], id="publish-names-other"),
        pytest.param([("app", "L1")], {"L1"}, True, None, {}, set(),
                     [({"zone/app", "zone/web", "zone/ops"}, None)], id="mark-branch-holds"),
        pytest.param([("docs:r1", "D1")], set(), False, None,
                     {"app": b"Squash app\n\nWuji-Zone: app\nWuji-Squash-Of: abc123\n\x00"}, {"app"},
                     [({"zone/app"}, "zone/app"), ({"zone/web", "zone/ops"}, None)],
                     id="docs-key-squash-on-origin"),
        pytest.param([("docs:r1", "D1")], set(), False, None,
                     {"app": b"Squash app\n\nWuji-Zone: app\nWuji-Squash-Of: abc123\n"
                             b"Wuji-Squash-Request: rwt-r1\n\x00"}, set(),
                     [({"zone/app", "zone/web", "zone/ops"}, None)], id="docs-key-request-squash"),
        pytest.param([("docs:r1", "D1")], set(), False, None,
                     {"app": b"Squash web\n\nWuji-Zone: web\nWuji-Squash-Of: abc123\n\x00"}, set(),
                     [({"zone/app", "zone/web", "zone/ops"}, None)], id="docs-key-other-zone-squash"),
    ],
)
def test_move_zones_published_before_unpublished(landing_case, rows, on_branch, mark, published, logs, squash_owed, expected):
    ports, team = landing_case
    team.m = {"base": "trunk", "land": {"orchestrator": "Orc-Dan"}}
    team.zones = {"app": [], "web": [], "ops": []}
    ports.files.write_text(team.dir / PUBLISHED_FILE, "".join(
        json.dumps({"time": "2026-01-01T00:00:00Z", "commit": "C1", "change_id": zone,
                    "zone": zone, "landed": landed}) + "\n" for zone, landed in rows
    ))
    if mark is True:
        ports.files.write_text(team.dir / MOVES_FILE, json.dumps({"app": PUBLISHED_MARK + "failed-after-publish"}))
    ports.history.squash_out = Mock(return_value=None)
    ports.history.codeteam_ccwuji = Mock(return_value={})
    def git(request):
        if request.argv[1] == "log":
            assert request.argv[2] == "--format=%B%x00"
            output = {f"refs/heads/zone/{zone}..trunk": log for zone, log in logs.items()}
            return 0, Result(0, output.get(request.argv[3], b""))
        return 0, Result(0 if request.argv[1] == "rev-parse" or request.argv[-2] in on_branch else 1)

    ports.proc.programs["git"] = git
    if mark in ("refused", "unrelated-refused"):
        refusal = f"refused@{refused_key(ports, team, None)}: squash is on origin"
        previous = {"web": refusal}
        if mark == "refused":
            previous["app"] = refusal
        ports.files.write_text(team.dir / MOVES_FILE, json.dumps(previous))
    ports.history.move_zones = Mock(side_effect=lambda repo, base, folders, **kwargs: {
        key: ZoneMove("moved", {}, None, None, None) for key in folders
    })

    moves_advance.move_zones_onto(ports, team, "trunk", ["app", "web", "ops"], published=published)

    calls = [(set(args[2]), kwargs["published"]) for args, kwargs in ports.history.move_zones.call_args_list
             if args[2] or kwargs["published"] is not None]
    assert calls == expected
    unmoved = {f"zone/{zone}" for zone, landed in rows if zone in team.zones and landed not in on_branch}
    unmoved |= {f"zone/{zone}" for zone in squash_owed}
    assert all(not ((folders - {named}) & unmoved) for folders, named in calls)


@pytest.mark.parametrize(
    "on_branch, app_value",
    [
        pytest.param(set(), PUBLISHED_MARK + "pending", id="row-not-on-branch"),
        pytest.param({"L1"}, "pending", id="row-on-branch"),
    ],
)
def test_move_published_zones_raise_marks_owed(landing_case, on_branch, app_value):
    ports, team = landing_case
    team.v55 = True
    team.m = {"base": "trunk", "land": {"orchestrator": "Orc-Dan"}}
    team.zones = {"app": [], "web": []}
    ports.files.write_text(team.dir / PUBLISHED_FILE, json.dumps(
        {"time": "2026-01-01T00:00:00Z", "commit": "C1", "change_id": "app", "zone": "app", "landed": "L1"}
    ) + "\n")
    ports.history.squash_out = Mock(side_effect=JjError("offline"))
    ports.proc.programs["git"] = lambda request: (
        0, Result(0 if request.argv[1] == "rev-parse" or request.argv[-2] in on_branch else 1)
    )

    with pytest.raises(SystemExit) as exited:
        publish.move_published_zones(ports, team, "web", "C2", "land")

    assert exited.value.code == 1
    record = json.loads(ports.files.read_text(team.dir / MOVES_FILE))
    assert (record["app"], record["web"]) == (app_value, PUBLISHED_MARK + "pending")


@pytest.mark.parametrize(
    "session, held", [("Coord-app", False), ("", False), (None, False), ("Coord-app", True)],
    ids=["worker", "empty", "unset", "worker-run-held"],
)
def test_zone_moves_unauthorized(landing_case, session, held):
    ports, team = landing_case
    team.m = {"land": {"orchestrator": "Orc-Dan"}}
    team.zones = {"app": []}
    if session is not None:
        ports.env["CODETEAM_SESSION"] = session
    ports.session = ports.env.get("CODETEAM_SESSION")
    ports.output = print
    ports.history.move_zones = Mock()
    if held:
        assert ports.files.lock(team.dir / "zone-moves-run.lock", timeout=0) is not None

    with pytest.raises(SystemExit) as error:
        commands(ports)["zone-moves"](team, SimpleNamespace())
    assert error.value.code == 5
    ports.history.move_zones.assert_not_called()


def test_zone_moves_run_held(landing_case, capsys):
    ports, team = landing_case
    team.m = {"base": "trunk", "land": {"orchestrator": "Orc-Dan"}}
    team.zones = {"app": []}
    ports.session = "creator"
    ports.output = print
    ports.files.write_text(team.dir / MOVES_FILE, '{"app": "later"}')
    ports.history.squash_out = Mock(return_value=None)
    ports.history.codeteam_ccwuji = Mock(return_value={})
    ports.history.move_zones = Mock(side_effect=lambda repo, base, folders, **kwargs: {
        key: ZoneMove("moved", {}, None, None, None) for key in folders
    })
    ports.proc.programs["git"] = lambda request: (0, Result(0 if request.argv[1] == "rev-parse" else 1))
    assert ports.files.lock(team.dir / "zone-moves-run.lock", timeout=0) is not None

    with pytest.raises(SystemExit) as error:
        commands(ports)["zone-moves"](team, SimpleNamespace())
    assert error.value.code == 3
    assert "a run of moves is going" in capsys.readouterr().err
    ports.history.move_zones.assert_not_called()
    assert ports.files.read_text(team.dir / MOVES_FILE) == '{"app": "later"}'


@pytest.mark.parametrize(
    "entry, zone, published",
    [
        ("retry", "docs:docs-seat-name-fix", None),
        ("retry", "web", "zone/web"),
        ("retry", "ghost", "zone/ghost"),
        ("publish", "docs:docs-seat-name-fix", None),
        ("publish", "web", "zone/web"),
        ("publish", "ghost", "zone/ghost"),
    ],
    ids=[
        "retry-docs-key", "retry-real-zone", "retry-unknown-zone",
        "publish-docs-key", "publish-real-zone", "publish-unknown-zone",
    ],
)
def test_published_zone_named(landing_case, monkeypatch, capsys, entry, zone, published):
    ports, team = landing_case
    team.v55 = True
    team.m = {"base": "trunk", "land": {"orchestrator": "Orc-Dan"}}
    team.zones = {"app": [], "web": []}
    ports.output = print
    record = '{\n "app": "failed-after-publish",\n "web": "failed-after-publish"\n}\n'
    ports.files.write_text(team.dir / MOVES_FILE, record)
    ports.history.squash_out = Mock(return_value=None)
    ports.history.codeteam_ccwuji = Mock(return_value={})
    branches = ("refs/heads/zone/app", "refs/heads/zone/web")
    ports.proc.programs["git"] = lambda request: (
        0, Result(0 if request.argv[1] == "rev-parse" and request.argv[-1] in branches else 1)
    )
    ports.history.move_zones = Mock(side_effect=(
        JjError("unknown zone ghost") if zone == "ghost" else
        lambda repo, base, folders, **kwargs: {key: ZoneMove("moved", {}, None, None, None) for key in folders}
    ))
    monkeypatch.setattr(retry, "published_rows", lambda *args: [{"zone": zone}])

    if entry == "retry":
        retry.retry_zone_moves(ports, team)
    elif zone == "ghost":
        with pytest.raises(SystemExit) as exited:
            publish.move_published_zones(ports, team, zone, "C1", "land")
        assert exited.value.code == 1
    else:
        publish.move_published_zones(ports, team, zone, "C1", "land")

    calls = ports.history.move_zones.call_args_list
    assert calls
    assert all(call.kwargs["published"] == published for call in calls)
    assert set(calls[-1].args[2]) == {"zone/app", "zone/web"}
    if zone == "ghost":
        err = capsys.readouterr().err
        assert (err == "v55 zone moves not retried: unknown zone ghost\n") if entry == "retry" else err.startswith(
            "land C1: moves after the publish failed: unknown zone ghost;"
        )
        assert json.loads(ports.files.read_text(team.dir / MOVES_FILE)) == {"app": "pending", "web": "pending"}


def test_retry_zone_moves_run_held(landing_case, monkeypatch):
    ports, team = landing_case
    team.v55 = True
    ports.files.write_text(team.dir / MOVES_FILE, '{"app": "later"}')
    move = Mock(return_value={})
    monkeypatch.setattr(moves_advance, "move_zones_onto", move)
    assert ports.files.lock(team.dir / "zone-moves-run.lock", timeout=0) is not None

    retry.retry_zone_moves(ports, team)

    move.assert_not_called()
    assert ports.files.read_text(team.dir / MOVES_FILE) == '{"app": "later"}'


def test_move_published_zones_holds_run_lock(landing_case, monkeypatch):
    ports, team = landing_case
    held = []

    def move(*args, **kwargs):
        token = ports.files.lock(team.dir / "zone-moves-run.lock", timeout=0)
        held.append(token is None)
        if token is not None:
            ports.files.unlock(token)
        return {}

    monkeypatch.setattr(moves_advance, "move_zones_onto", move)
    publish.move_published_zones(ports, team, "app", "C1", "land")

    assert held == [True]
    token = ports.files.lock(team.dir / "zone-moves-run.lock", timeout=0)
    assert token is not None
    ports.files.unlock(token)
