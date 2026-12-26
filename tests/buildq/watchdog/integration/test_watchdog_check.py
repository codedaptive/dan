# codechi:test zit
"""Watchdog pass ordering, runner selection and team notifications."""
import json
from pathlib import Path
from unittest.mock import patch

import pytest
from dan.buildq.watchdog import check as cycle
from dan.buildq.watchdog import check_teams as teams
from dan.buildq.watchdog.manifests import manifests
from dan.buildq.watchdog.runner_problems import runner_problems
from dan.buildq.watchdog.tell_orchestrator import tell_orchestrator
from dan.model.jobs import OLD_PREFIX as OLD_LABEL_PREFIX
from dan.model.jobs import PREFIX as LABEL_PREFIX
from dan.model.process import Result

LAND = f"{LABEL_PREFIX}.codeteam-land.demo"
RECHECK = f"{LABEL_PREFIX}.codeteam-recheck.demo"
VALIDATE = f"{LABEL_PREFIX}.codeteam-validate.demo"
OLD_LAND = f"{OLD_LABEL_PREFIX}.codeteam-land.demo"
OLD_RECHECK = f"{OLD_LABEL_PREFIX}.codeteam-recheck.demo"
OLD_VALIDATE = f"{OLD_LABEL_PREFIX}.codeteam-validate.demo"
DOWN = ["landing queue runner not running", "recheck runner not running", "validation runner not running"]
FULL = OSError(28, "No space left on device")


def team_tree(ports, manifest, marked=True, fresh=True, extra_text=""):
    root = ports.home / "scratch-team"
    v2 = root / "team/v2"
    ports.files.ensure_folder(v2)
    ports.files.ensure_folder(manifest.parent)
    if marked:
        ports.files.write_atomic(v2 / "up", "")
    if fresh:
        ports.files.write_atomic(v2 / "heartbeat", "")
    ports.files.write_atomic(manifest, f'worktree_root = "{root}"\n[land]\nenabled = true\n{extra_text}')
    return v2 / "heartbeat"


@pytest.fixture
def messages(ports):
    sent = []
    def tool(request):
        sent.append(list(request.argv))
        return 0, Result(0)
    for checkout in [ports.root, Path("/x/jj"), ports.home / "jj"]:
        ports.proc.programs[str(checkout / "v2/bin/codeteam2")] = tool
    return sent


def test_runner_problems(ports):
    running = (0, "state = running")
    rows = {
        "new-only": ({LAND: running, RECHECK: running, VALIDATE: running}, [],
                     [LAND, RECHECK, VALIDATE]),
        "old-only": ({OLD_LAND: running, OLD_RECHECK: running, OLD_VALIDATE: running}, [],
                     [LAND, OLD_LAND, RECHECK, OLD_RECHECK, VALIDATE, OLD_VALIDATE]),
        "both": ({LAND: running, RECHECK: running, VALIDATE: running,
                  OLD_LAND: running, OLD_RECHECK: running, OLD_VALIDATE: running}, [],
                 [LAND, RECHECK, VALIDATE]),
        "neither": ({}, DOWN, [LAND, OLD_LAND, RECHECK, OLD_RECHECK, VALIDATE, OLD_VALIDATE]),
        "new-waiting-old-running": ({LAND: running, RECHECK: (0, "state = waiting"),
                                     OLD_RECHECK: running, VALIDATE: running},
                                    ["recheck runner not running"], [LAND, RECHECK, VALIDATE]),
        "failed-print": ({LAND: running, RECHECK: running, VALIDATE: (1, "state = running")},
                         ["validation runner not running"], [LAND, RECHECK, VALIDATE, OLD_VALIDATE]),
    }
    for name, (answers, problems, labels) in rows.items():
        service = ports.launchd
        service.queries.clear()
        service.loaded.clear()
        service.running.clear()
        for label, (code, detail) in answers.items():
            if not code:
                service.loaded[label] = object()
                if detail == "state = running":
                    service.kickstart(label)
        assert runner_problems(ports, "demo") == problems, name
        assert service.queries == labels, name


@pytest.mark.parametrize("marked", [False, True])
def test_check_teams_respects_up_marker_for_placed_manifest(ports, messages, marked):
    manifest = ports.home / "devlop/team-demo/team/manifest/demo.toml"
    team_tree(ports, manifest, marked, fresh=False)
    teams.check_teams(ports)
    loops = [argv for argv in messages if argv[1] == "ensure-loop"]
    assert loops == ([[str(ports.root / "v2/bin/codeteam2"), "ensure-loop", str(manifest)]] if marked else [])
    if not marked:
        assert not ports.panes.notifications
        assert not messages


@pytest.mark.parametrize("extra_text, expected", [
    pytest.param('[v2]\nherdr_session = "other-session"\n', "other-session", id="v2-session"),
    pytest.param('[[v2]]\nherdr_session = "other-session"\n', "codeteam", id="v2-not-table"),
    pytest.param("", "codeteam", id="no-v2-session"),
])
def test_check_teams_ensure_loop_session(ports, extra_text, expected):
    manifest = ports.root / "teams/demo.toml"
    team_tree(ports, manifest, fresh=False, extra_text=extra_text)
    calls = []

    def tool(request):
        calls.append(request)
        return 0, Result(0)

    ports.proc.programs[str(ports.root / "v2/bin/codeteam2")] = tool
    teams.check_teams(ports)
    loops = [call for call in calls if call.argv[1] == "ensure-loop"]
    assert len(loops) == 1
    assert loops[0].argv[2] == str(manifest)
    assert loops[0].env["HERDR_SESSION"] == expected


def test_check_teams_continues_after_non_table_land(ports, messages):
    bad = ports.root / "teams/aaa.toml"
    good = ports.root / "teams/demo.toml"
    team_tree(ports, good)
    ports.files.write_atomic(bad, f'worktree_root = "{ports.home / "scratch-team"}"\nland = "x"\n')
    assert manifests(ports) == [bad, good]

    teams.check_teams(ports)

    assert [body for _, body in ports.panes.notifications] == DOWN
    assert [title for title, _ in ports.panes.notifications] == ["ccdan watchdog: demo"] * 3
    state = json.loads(ports.files.read_text(ports.root / "run/watchdog.json"))
    assert set(state) == {"demo: landing queue", "demo: recheck runner", "demo: validation runner", "told"}


def test_check_teams_uses_resolved_manifest_stem_for_runner_labels(ports, messages):
    target = ports.home / "devlop/team-jin/team/manifest/jin.toml"
    team_tree(ports, target)
    ports.files.ensure_folder(ports.root / "teams")
    ports.files.symlink(ports.root / "teams/jin-team.toml", target)
    labels = [f"{LABEL_PREFIX}.codeteam-{runner}.jin" for runner in ("land", "recheck", "validate")]
    for label in labels:
        ports.launchd.loaded[label] = object()
        ports.launchd.kickstart(label)
    with patch.object(teams, "runs_from", wraps=teams.runs_from) as lookup:
        teams.check_teams(ports)
    assert manifests(ports) == [target]
    lookup.assert_called_once_with(ports, "jin")
    assert ports.launchd.queries == labels
    assert not messages


def test_check_reports_all_runner_problems_for_land_enabled_team(ports, messages):
    team_tree(ports, ports.root / "teams/demo.toml")
    ports.rules.free_gib = lambda *a, **kw: 200
    with patch.object(teams, "tell_orchestrator", wraps=tell_orchestrator) as tell:
        cycle.check(ports)
    assert [body for _, body in ports.panes.notifications] == DOWN
    assert [title for title, _ in ports.panes.notifications] == ["ccdan watchdog: demo"] * 3
    assert [call.args[5] for call in tell.call_args_list] == DOWN
    assert [argv[1] for argv in messages] == ["say"] * 3
    episodes = {"demo: landing queue", "demo: recheck runner", "demo: validation runner"}
    state = json.loads(ports.files.read_text(ports.root / "run/watchdog.json"))
    assert set(state) == episodes | {"told"}
    assert set(state["told"]) == episodes


@pytest.mark.parametrize("failure", ["disk_emergency", "check_teams", "sweep_disk"])
def test_each_part_runs_in_order_when_one_fails(ports, failure, monkeypatch, capsys):
    ran = []
    def part(name, step):
        def run(*args, **kwargs):
            ran.append(step)
            if name == failure:
                raise FULL
        return run
    ports.rules.free_gib = lambda *a, **kw: 200
    for name, step in [("sweep_queue", "queue"), ("disk_emergency", "emergency"), ("sweep_disk", "disk")]:
        monkeypatch.setattr(cycle, name, part(name, step))
    ports.rules.sweep_stale_targets = part("sweep_stale_targets", "stale")
    ports.rules.prune_reused_trees = part("prune_reused_trees", "prune")
    if failure == "check_teams":
        monkeypatch.setattr(ports.files, "write_atomic", part("check_teams", "teams"))
    else:
        monkeypatch.setattr(cycle, "check_teams", lambda p: (ran.append("teams"), teams.check_teams(p)))
    cycle.check(ports)
    assert ran == ["queue", "emergency", "disk", "stale", "prune", "teams"]
    log = capsys.readouterr().out
    assert failure + " failed" in log and "OSError" in log
    if failure != "check_teams":
        assert json.loads(ports.files.read_text(ports.root / "run/watchdog.json")) == {}


@pytest.mark.parametrize("loop", [False, True])
def test_check_teams_tells_the_orchestrator(ports, loop):
    hb = team_tree(ports, ports.root / "teams/demo.toml")
    later = 1000 + 6 * 3600 + 1
    sent = []
    for at, problems in ([(1000, ["loop heartbeat missing"])] if loop else
                         zip([1000, 1300, 1600, 1900, later], [DOWN[:1], [], DOWN[:1], [], DOWN[:1]])):
        ports.clock.wall_ns = at * 10**9
        ports.files.write_atomic(hb, "")
        with patch.object(teams, "runner_problems", return_value=problems), patch.object(
                teams, "tell_orchestrator", side_effect=lambda *a: sent.append((at, a[5]))):
            teams.check_teams(ports)
    assert sent == ([] if loop else [(1000, DOWN[0]), (later, DOWN[0])])


@pytest.mark.parametrize("current", [True, False])
def test_the_note_goes_through_the_teams_own_codeteam2_to_its_orchestrator(ports, messages, current):
    service = ports.launchd
    service.loaded[OLD_LAND] = object()
    service.stopped[OLD_LAND] = ("waiting", 2)
    if current:
        service.loaded[LAND] = object()
        service.stopped[LAND] = ("spawn scheduled", 1)
    tell_orchestrator(ports, Path("/x/jj"), Path("/x/jj/teams/demo.toml"), Path("/x/team-demo"), "demo", DOWN[0])
    argv, = messages
    assert argv[:7] == ["/x/jj/v2/bin/codeteam2", "say", "/x/jj/teams/demo.toml", "general", "ccdan", "NOTE", "orc"]
    assert ("spawn scheduled" if current else "waiting") in argv[7]
    assert ("last exit code 1" if current else "last exit code 2") in argv[7]
    assert ("waiting" if current else "spawn scheduled") not in argv[7]
    assert service.queries == ([LAND] if current else [LAND, OLD_LAND])


def test_tell_orchestrator_expands_checkout_home(ports, messages):
    tell_orchestrator(ports, "~/jj", ports.home / "demo.toml", ports.home, "demo", DOWN[0])
    assert messages[0][0] == str(ports.home / "jj/v2/bin/codeteam2")
    assert f"ccdan land {ports.home / 'demo.toml'} service install" in messages[0][7]
