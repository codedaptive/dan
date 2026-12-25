"""Per-test state, scenario builders and session cleanup for v2."""
import json
import os
import sys
import time
from pathlib import Path

# Every v2 test runs in UTC, the zone Jin runs every test in, so a fixture's local clock (dan.testing.deck's NOW is
# 15:00 local) and the goldens rendered from it are one instant on every host. Set before any test module imports it.
os.environ["TZ"] = "UTC"
time.tzset()
from types import SimpleNamespace

import pytest
from dan.testing.stagger import Clock as Clock
from dan.testing import scheduler as loop
from dan.testing.scheduler import FakeStore
from dan.testing.scheduler_panes import FakeHerdr, owned, seed_owned as seed_owned
from dan.testing.scheduler_team import FakeTeam

from loop_support import DiskTeam, SCREEN_EMPTY, make_runtime
from dan.team.team import Team
from dan.testing.team import team_inputs as make_inputs


@pytest.fixture(autouse=True)
def isolate_model_turns(tmp_path, monkeypatch):
    monkeypatch.setenv("CODETEAM_MODEL_TURNS", str(tmp_path / "model-turns.json"))
    monkeypatch.setenv("CODETEAM_RESUME_TURN", str(tmp_path / "resume-turn.json"))


@pytest.fixture(autouse=True)
def loop_machine(tmp_path):
    loop.reset(tmp_path)


@pytest.fixture
def docs_dispatch(tmp_path: Path):

    def build(mode=None, *, missing_seat=False, real=False, halted=False):
        team = FakeTeam(tmp_path, [] if missing_seat else ["writer"])
        team.t.m = {"seats": {"docs": "writer"}}
        store, logs = FakeStore(), []
        if real:
            team.halted = lambda: halted
            herdr = FakeHerdr({"writer": "idle"})
            herdr.screen = "❯ "
            herdr.births["writer"] = 1000.0
            team.state = {"writer": {"first_turn_seen": True}}
            owned(herdr, team.state, "writer")
            rt = make_runtime(team, log=logs.append, herdr=herdr, store=store)
            return SimpleNamespace(team=team, store=store, rt=rt, logs=logs, herdr=herdr)

        clock, starts, deliveries = Clock(), [], []
        rt = make_runtime(team, log=logs.append, herdr=FakeHerdr({}), store=store, transport=object())

        def start(s, st, resume=False):
            starts.append(s.key)
            mids = [row["id"] for row in store.pending(s.key)]
            for mid in mids:
                store.mark(mid, "delivered")
            st.setdefault(s.key, {}).update(starting_at=clock.now(), first_turn_seen=False, awaiting_turn=False,
                                           last_mids=[], startup_mids=mids)
            return True

        rt.start = start

        def deliver(s, mids, st):
            mids = [mids] if isinstance(mids, int) else list(mids)
            if mode == "claim-skip" and not deliveries and store.rows[1]["state"] == "queued":
                return
            deliveries.append((s.key, mids))
            if mode == "raise-first" and len(deliveries) == 1:
                raise RuntimeError("delivery broken")
            if mode == "defer-second" and len(deliveries) == 2:
                return
            for mid in mids:
                store.mark(mid, "delivered")
            st[s.key].update(last_mids=mids, awaiting_turn=True)

        rt.deliver = deliver
        return SimpleNamespace(team=team, store=store, rt=rt, clock=clock, logs=logs,
                               starts=starts, deliveries=deliveries)

    return build

@pytest.fixture
def team_inputs():
    return make_inputs


@pytest.fixture
def external_seat_team(tmp_path):
    manifest, settings, ports = make_inputs(
        tmp_path, assistants={"Helper": {}, "Backporter": {"external": True, "home": str(tmp_path / "backporter")},
                              "Drifter": {"external": True}}, lanes=["alpha"])
    return Team(manifest, settings, ports)


@pytest.fixture
def external_seat_verbs(external_seat_team, session, roles):
    from dan.adapters.files import LocalFiles
    from dan.fakes.memory_catalog import FakeMemoryCatalog
    from dan.fakes.seat_roles import FakeSeatRoles
    from dan.fakes.team_memory import FakeTeamMemory
    from dan.model.allows import allows
    from dan.seat.seat_memory_access import seat_memory_access
    from dan.testing.commands import commands

    env = {"CODETEAM_SESSION": session}
    seat_roles = FakeSeatRoles({
        "orc": "repo-orchestrator", "Backporter": "backporter", "Drifter": "backporter", **roles,
    })
    catalog = FakeMemoryCatalog({
        "repo-orchestrator": {"repo": "read-write", "handoff": "team"},
        "backporter": {"repo": "read-write", "handoff": "own"},
        "test-runner": {"repo": "none", "handoff": "none"},
    })

    def check(scope, kind, action, *, target=None):
        held = seat_memory_access(seat_roles, catalog, env, kind, scope, target=target)
        return None if allows(held, action) else f"role={seat_roles.role(session)} needed={action} held={held}"

    external_seat_team.memory = FakeTeamMemory()
    output = []
    ports = commands(env=env, files=LocalFiles(), out=output.append, memory_check=check)
    return external_seat_team, ports, output


@pytest.fixture
def land_records(tmp_path):
    land = tmp_path / "land"
    for folder in ("wo", "queue"):
        (land / folder).mkdir(parents=True)

    def write_record(path, content):
        if isinstance(content, bytes):
            (land / path).write_bytes(content)
        else:
            (land / path).write_text(content)

    return land, write_record


@pytest.fixture
def exit_dialog_setup(tmp_path):
    store = FakeStore()
    team = DiskTeam(tmp_path, ["extract"])
    team.t.home = team.dir
    team.render_roles = lambda: None
    herdr = FakeHerdr({"extract": "idle"})
    logs = []
    rt = make_runtime(team, log=logs.append, herdr=herdr, store=store)
    return SimpleNamespace(team=team, herdr=herdr, store=store, rt=rt, logs=logs,
                           session=team.sessions()[0])


def _halt_team(root, enabled):
    """A team at root with lanes alpha and beta and each lane's ledger file; returns it and its zone folders."""
    team = Team(*make_inputs(root, product="fake", lanes=["alpha", "beta"],
                             manifest={"repo_name": "fixture", "land": {"enabled": enabled}}))
    team.poll_s = 0
    files = team.ports.files
    for lane in ("alpha", "beta"):
        ledger = root / "workcrews" / lane / "ledger" / "orders" / "order.txt"
        files.ensure_folder(ledger.parent)
        files.write_text(ledger, "ledger contents\n")
    return team, ([root / "workcrews" / lane / f"fixture-exchange-{lane}" for lane in ("alpha", "beta")]
                  + ([root / "zwt" / lane for lane in ("alpha", "beta")] if enabled else []))


def _halt_zone(files, zone, enclosed):
    """zone with tracked source.txt and build output. Enclosed: the repo is at the zone's parent, which gets build
    output too."""
    files.ensure_folder(zone)
    files.write_text(zone / "source.txt", "tracked source\n")
    loop.machine.git.init(str(zone.parent if enclosed else zone))
    for place in (zone, zone.parent) if enclosed else (zone,):
        for output in ("cargo-target", "target", ".build"):
            files.ensure_folder(place / output)
            files.write_text(place / output / "artifact", "build output\n")


@pytest.fixture
def halt_teams(tmp_path, monkeypatch):
    """Team records are scoped to tmp_path. Git, processes, store and clock share the loop machine."""
    from dan.testing.commands import commands
    from dan.model.process import Result
    from dan.team.constants import CT_HOME

    files = None

    def clean(request):
        assert request.argv == ("make", "--no-print-directory", "-C", request.cwd, "-f", str(CT_HOME / "zone" / "zone.mk"),
                                "zone-clean")
        assert "MAKEFILES" not in request.env
        assert request.env["CODETEAM_HOME"] == str(CT_HOME)
        for name in ("cargo-target", "target", ".build"):
            artifact = Path(request.cwd) / name / "artifact"
            assert artifact.is_relative_to(tmp_path)
            files.remove_tree(artifact.parent)
        return 0, Result(0)

    loop.machine.proc.programs["make"] = clean
    def build(case, enabled):
        nonlocal files
        roots, teams, zones = [tmp_path / "halted", tmp_path / "other"], [], []
        for root in roots:
            team, team_zones = _halt_team(root, enabled)
            teams.append(team)
            zones.append(team_zones)
            for zone in team_zones:
                _halt_zone(team.ports.files, zone, case == "not-own-work-tree" and zone == zones[0][0])
        files = teams[0].ports.files
        ports = commands(files=files, zone_folders=lambda team, lanes: zones[teams.index(team)],
                         someone_inside=lambda folder: case == "someone-inside" and Path(folder) == zones[0][0])
        rt = make_runtime(teams[0], log=[].append, herdr=FakeHerdr({}), store=FakeStore())
        return SimpleNamespace(roots=roots, teams=teams, zones=zones, rt=rt, commands=ports)

    return build

@pytest.fixture
def bind_patrol():
    def bind(team):
        team.ports.files.ensure_folder(team.dir)
    return bind


@pytest.fixture
def outside_home_backporter(tmp_path):
    """A builder: build(mtime) writes a demo manifest whose Backporter's home sits outside the team root (root itself
    is not created), with one transcript (5 input, 9 output tokens) dated mtime in that home's project folder."""
    from status_counts.project_folder import project_folder

    def build(mtime):
        home = tmp_path / "home"
        root = home / "devlop" / "team-demo"
        assistant_home = home / "devlop" / "demo-backporter"
        projects = home / ".claude" / "projects"
        manifest = tmp_path / "demo.toml"
        manifest.write_text(f'product = "demo"\nrepo = "{home / "devlop" / "repo"}"\n[[assistants]]\n'
                            f'name = "Backporter"\nrole = "backporter"\nhome = "{assistant_home}"\n')
        folder = projects / project_folder(str(assistant_home))
        folder.mkdir(parents=True)
        transcript = folder / "session-one.jsonl"
        records = [{"type": "agent-name", "agentName": "Backporter"},
                   {"type": "assistant", "timestamp": "2026-11-18T12:00:00Z",
                    "message": {"id": "m1", "usage": {"input_tokens": 5, "output_tokens": 9}, "content": []}}]
        transcript.write_text(''.join(json.dumps(record) + '\n' for record in records))
        os.utime(transcript, (mtime,) * 2)
        return SimpleNamespace(home=home, root=root, projects=projects, manifest=manifest)
    return build


@pytest.fixture
def seat_transcripts(tmp_path):
    """Transcripts (mtime 200) for the demo team's own folder, its repo, a seat inside the sibling team
    team-demo-extra and a seat outside every team."""
    from status_counts.project_folder import project_folder

    home = tmp_path / "home"
    projects = home / ".claude" / "projects"
    team = home / "devlop" / "team-demo"
    sibling = home / "devlop" / "team-demo-extra"
    repo = home / "devlop" / "repo"
    sibling_seat = sibling / "backporter"
    outside_seat = home / "devlop" / "demo-backporter"
    (team / "workcrews" / "v2").mkdir(parents=True)
    sibling.mkdir(parents=True)
    for path, session in ((team / "workcrews" / "v2", "own"), (repo, "repo"),
                          (sibling_seat, "sibling-seat"), (outside_seat, "outside-seat")):
        folder = projects / project_folder(str(path))
        folder.mkdir(parents=True)
        transcript = folder / f"{session}.jsonl"
        transcript.write_text('{}\n')
        os.utime(transcript, (200, 200))
    return SimpleNamespace(home=home, projects=projects, repo=repo, sibling_seat=sibling_seat,
                           outside_seat=outside_seat)


@pytest.fixture
def lists_case(tmp_path):
    import tomllib
    from dan.testing.team import write_tasks

    def build(settings, tasks):
        team = Team(*make_inputs(tmp_path, lanes=["alpha"], assistants={"designer": {"role": "designer"}},
                                cfg=tomllib.loads(settings)))
        write_tasks(team.ports, tasks)
        return team

    return build

@pytest.fixture
def tilde_home(tmp_path, monkeypatch):
    """HOME at tmp_path/home, and the cwd at tmp_path, so a path left as ~/... lands in ./~ and not under HOME."""
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.chdir(tmp_path)
    return home


@pytest.fixture
def patrol_inputs():
    from dan.testing.patrol import patrol_inputs as make_patrol
    return make_patrol

@pytest.fixture
def docs_review_scenario(tmp_path, monkeypatch):
    from dan.testing.docs_review import docs_review_scenario as scenario
    return scenario(tmp_path, monkeypatch, make_runtime, SCREEN_EMPTY)

@pytest.fixture
def no_live_teams(tmp_path, monkeypatch):
    """No test reads the live teams/ folder: the checkout's teams/ is an empty tmp folder unless a test fills it."""
    from dan.cli import peers as peers_module
    teams = tmp_path / "teams"
    monkeypatch.setattr(peers_module, "TEAMS", teams)
    return teams


@pytest.fixture
def memory_check():
    from dan.fakes.memory_check_table import MemoryCheckTable

    seats = {"orc": "repo-orchestrator", "lead": "request-lead", "peer": "request-lead", "runner": "test-runner",
             "narrow": "repo-designer"}
    access = {
        "repo-orchestrator": {"repo": "read-write", "central": "read-write", "handoff": "team"},
        "repo-designer": {"repo": "read-write", "central": "read-write", "handoff": "team"},
        "request-lead": {"repo": "read-write", "central": "none", "handoff": "own"},
        "test-runner": {"repo": "none", "central": "none", "handoff": "none"},
        "test-writer": {"repo": "none", "central": "none", "handoff": "none"},
    }
    return lambda seat: MemoryCheckTable(
        seat, seats, access, manifest="/scratch/team.toml", narrowing={"narrow": {"handoff": "own"}})


@pytest.fixture
def memory_verbs():
    from unittest.mock import Mock

    from dan.fakes.memory_catalog import FakeMemoryCatalog
    from dan.fakes.seat_roles import FakeSeatRoles
    from dan.fakes.team_memory import FakeTeamMemory
    from dan.model.allows import allows
    from dan.model.team_memory_error import TeamMemoryError
    from dan.seat.seat_memory_access import seat_memory_access
    from dan.testing.commands import SayTeam, commands

    policy = {
        "repo-orchestrator": {"repo": "read-write", "central": "read-write", "handoff": "team"},
        "spec-guard": {"repo": "read-write", "central": "none", "handoff": "own"},
        "zone-coordinator": {"repo": "read-write", "central": "none", "handoff": "own"},
        "spec-guard-check": {"repo": "none", "central": "none", "handoff": "none"},
        "test-runner": {"repo": "none", "central": "none", "handoff": "none"},
    }
    default_roles = {"orc": "repo-orchestrator", "kong": "spec-guard"}

    class DownMemory:
        def fail(self, *args, **kwargs):
            raise TeamMemoryError("store down")

        write_handoff = handoff = decide = decisions = set_milestone_status = milestone_status = open_questions = fail

    class UntouchedMemory:
        def fail(self, *args, **kwargs):
            raise AssertionError("central memory accessed")

        handoff = write_handoff = decide = decisions = set_milestone_status = milestone_status = fail

    def build(session="orc", memory=None, down=False, roles=None, table=None, central=None):
        loop.clock.wall_ns = 1_767_225_600_000_000_000
        output, checks = [], []
        env = {} if session is None else {"CODETEAM_SESSION": session}
        seat_roles = FakeSeatRoles(default_roles if roles is None else roles)
        catalog = FakeMemoryCatalog(policy if table is None else table)

        def check(scope, kind, action, *, target=None):
            held = seat_memory_access(seat_roles, catalog, env, kind, scope, target=target)
            role = seat_roles.role(session) if session is not None else None
            rule = f"role={role} kind={kind} scope={scope} needed={action} held={held}"
            if target is not None:
                rule += f" target={target}"
            answer = None if allows(held, action) else rule
            checks.append(answer)
            return answer

        ports = commands(env=env, out=output.append, err=output.append, memory_check=Mock(wraps=check))
        team = SayTeam()
        original_session = team.session
        extra_seats = {key: SimpleNamespace(key=key, display=key.title(), home=None)
                       for key in ("runner", "checker", "missing", "coord")}
        team.session = lambda name: extra_seats.get(name) or original_session(name)
        team.managed = team.session
        team.answering = lambda name: [seat for seat in (team.session(name),) if seat is not None]
        team.team_json = lambda: team.t.m
        team.ports.seats.launch_target = lambda team, key, resume_sid=None: SimpleNamespace(
            session_dir=loop.root / "launch-target" / f"{key}-session"
        )
        team.memory = DownMemory() if down else memory if memory is not None else FakeTeamMemory()
        if central == "missing":
            from functools import partial
            from codeteam2.lazy_team_memory import LazyTeamMemory
            from dan.program.team_memory import central_memory

            path = loop.root / "machine.toml"
            loop.write(path, '[memory.policy]\ncatalog = "/scratch"\n')
            team.central_memory = LazyTeamMemory(partial(central_memory, "team", loop.root, path,
                                                        repo_url=None, files=loop.files))
        else:
            team.central_memory = FakeTeamMemory(central=True) if central else UntouchedMemory()
        return SimpleNamespace(ports=ports, team=team, output=output, checks=checks)

    return build


@pytest.fixture
def memory_refusal():
    from unittest.mock import Mock, patch
    from dan.fakes.team_memory import FakeTeamMemory

    def verify(s, command, args, verb, check_args, check_kwargs=None):
        from dan.model.decision import Decision
        from dan.model.milestone_status import MilestoneStatus

        memory = s.team.memory
        memory.decide(Decision("existing", "2025-12-31", "kong", "existing decision"))
        memory.set_milestone_status(MilestoneStatus("2025-12-31", "kong", "existing status"))
        before = (memory.handoff("orc"), memory.handoff("kong"), memory.decisions(replaced=True),
                  memory.milestone_status())
        central = s.team.central_memory
        if isinstance(central, FakeTeamMemory):
            central.decide(Decision("central", "2025-12-31", "orc", "central decision"))
            central.set_milestone_status(MilestoneStatus("2025-12-31", "orc", "central status"))
            central_before = (central.decisions(replaced=True), central.milestone_status())
        else:
            central_before = None
        files = {path: loop.files.read_bytes(path) for path in loop.files.walk_files(loop.root)}
        methods = ("handoff", "write_handoff", "decisions", "decide", "milestone_status", "set_milestone_status")
        spies = {name: Mock(wraps=getattr(memory, name)) for name in methods}
        central_spies = {name: Mock(wraps=getattr(central, name)) for name in methods}
        file_spies = {name: Mock(wraps=getattr(loop.files, name)) for name in ("exists", "read_text", "read_bytes")}
        with patch.multiple(memory, **spies), patch.multiple(central, **central_spies), patch.multiple(loop.files, **file_spies):
            with pytest.raises(SystemExit) as exc:
                command(s.ports, s.team, None, args)
            assert all(not spy.called for spy in spies.values())
            assert all(not spy.called for spy in central_spies.values())
            assert all(not spy.called for spy in file_spies.values())
        assert isinstance(exc.value.code, str) and exc.value.code.startswith(f"codeteam2 {verb}:")
        assert s.checks[-1] in exc.value.code
        s.ports.memory_check.assert_called_once_with(*check_args, **(check_kwargs or {"target": None}))
        assert (memory.handoff("orc"), memory.handoff("kong"), memory.decisions(replaced=True),
                memory.milestone_status()) == before
        if central_before is not None:
            assert (central.decisions(replaced=True), central.milestone_status()) == central_before
        assert {path: loop.files.read_bytes(path) for path in loop.files.walk_files(loop.root)} == files
        assert not s.output
        s.ports.post.assert_not_called()
        s.ports.open_team.assert_not_called()

    return verify


@pytest.fixture(scope="session", autouse=True)
def close_web_interpreter():
    yield
    if "deck_support" in sys.modules:
        start = sys.modules["deck_support"].node_process
        if hasattr(start, "child"):
            with start.child as proc:
                proc.stdin.close()
                assert proc.wait(timeout=5) == 0
            del start.child
