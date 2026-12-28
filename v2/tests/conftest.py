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
from dan.paths.env_name import env_name
from dan.testing.stagger import Clock as Clock
from dan.testing import scheduler as loop
from dan.testing.scheduler import FakeStore
from dan.testing.scheduler_panes import FakeHerdr, owned, seed_owned as seed_owned
from dan.testing.scheduler_team import FakeTeam

from loop_support import DiskTeam, SCREEN_EMPTY, make_runtime
from dan.team.team import Team
from dan.testing.team import team_inputs as make_inputs, SAVE_PUSH_OFF


@pytest.fixture(autouse=True)
def isolate_model_turns(tmp_path, monkeypatch):
    monkeypatch.setenv(env_name("CODETEAM_MODEL_TURNS"), str(tmp_path / "model-turns.json"))
    monkeypatch.setenv(env_name("CODETEAM_RESUME_TURN"), str(tmp_path / "resume-turn.json"))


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
def docs_dispatch_scenario(docs_dispatch):
    from dataclasses import replace
    from unittest.mock import Mock

    def build(case, mode, missing_seat):
        dispatch = docs_dispatch(mode, missing_seat=missing_seat)
        first_row = {"id": 1, "squash": "abc123", "requests": ["alpha", "beta"], "files": ["a.py", "b.py"]}
        second_row = {"id": 2, "squash": "def456", "requests": ["gamma"], "files": ["c.py"]}
        first = {**first_row, "squash": ["abc123"], "jobs": [first_row]}
        second = {**second_row, "squash": ["def456"], "jobs": [second_row]}
        if case == "coalesced":
            first_row = {"id": 1, "squash": "abc123", "requests": ["alpha"], "files": ["a.py"]}
            second_row = {"id": 3, "squash": "def456", "requests": ["beta"], "files": ["a.py"]}
            first = {"id": 3, "squash": ["abc123", "def456"], "requests": ["alpha", "beta"],
                     "files": ["a.py"], "jobs": [first_row, second_row]}
        reader = Mock(return_value=None if case == "empty" else first)
        done = Mock()
        load = Mock(return_value=SimpleNamespace(docs_next=reader, docs_done=done))
        if case == "error":
            reader.side_effect = RuntimeError("reader broken")
        if case == "missing-reader":
            load.side_effect = FileNotFoundError("reader missing")
        st = {"writer": {"first_turn_seen": True, "awaiting_turn": case == "awaiting-other"}}
        status = {"writer": "absent" if case in ("absent", "cold-start") else "done" if case == "done" else "idle"}
        dispatch.rt.ports = replace(dispatch.rt.ports, docs_queue=load)
        dispatch.rt.docs(status, st, 1000.0)
        def check_first_delivery():
            assert dispatch.starts == [] and len(dispatch.store.rows) == 1
            row = dispatch.store.rows[1]
            assert row["target"] == "writer"
            tokens = ("job 3", "abc123", "def456", "alpha", "beta", "a.py") if case == "coalesced" else (
                "job 1", "abc123", "alpha", "beta", "a.py", "b.py")
            assert all(token in row["body"] for token in tokens)
            assert dispatch.deliveries == [("writer", [1])]
            done.assert_not_called()

        return SimpleNamespace(dispatch=dispatch, reader=reader, done=done, load=load, st=st,
                               status=status, second=second, check_first_delivery=check_first_delivery)

    return build


@pytest.fixture
def rollout_stand_in():
    def copy(codex_home: Path, name: str, lines=None) -> Path:
        source = Path(__file__).parent / "fixtures/codex/sessions/2026/12/23" / name
        records = source.read_text().splitlines(keepends=True)
        path = codex_home / "sessions/2026/12/23" / name
        loop.write(path, "".join(records[i - 1] for i in lines) if lines is not None else "".join(records))
        return path

    return copy


def _scenario(root):
    from dataclasses import replace
    from functools import partial
    from unittest.mock import Mock
    from dan.testing.scheduler_codex import install_record_stand_in, with_typing

    team = FakeTeam(root, ["a"])
    team.settings = SimpleNamespace(install_record=install_record_stand_in("/opt/codex/bin/codex"))
    herdr = with_typing(FakeHerdr({"a": "idle"}), loop.clock)
    herdr.screen = SCREEN_EMPTY
    seed_owned(herdr, team)
    team.state["a"]["sid"] = "T"
    store = loop.FakeMailStore(loop.clock)
    rt = make_runtime(team, log=Mock(), herdr=herdr, store=store)
    rt.ports = replace(rt.ports, child_env=partial(dict, HOME=str(root / "home")))
    return team, herdr, store, rt


@pytest.fixture
def scenario(tmp_path):
    return _scenario(tmp_path)


@pytest.fixture
def team_zit_path(tmp_path):
    folder = tmp_path / "team-zit"
    folder.mkdir()
    return folder


@pytest.fixture
def team_zit_scenario(team_zit_path):
    return _scenario(team_zit_path)


@pytest.fixture
def fail_fault_append(monkeypatch):

    def install(rt, path):
        append = rt.files.append
        failed = []

        def append_or_fail(target, data, **kwargs):
            if Path(target) == path:
                failed.append(target)
                raise OSError("fault log unavailable")
            return append(target, data, **kwargs)

        monkeypatch.setattr(rt.files, "append", append_or_fail)
        return failed

    return install


@pytest.fixture
def hold_fault_lock(monkeypatch):
    def install(rt, path):
        lock = rt.files.lock
        attempts = []

        def lock_or_hold(target, **kwargs):
            if str(target) == f"{path}.lock":
                attempts.append(target)
                return None
            return lock(target, **kwargs)

        monkeypatch.setattr(rt.files, "lock", lock_or_hold)
        return attempts

    return install


@pytest.fixture
def fail_fault_note(monkeypatch):
    def install(store, error):
        add = store.add

        def add_or_fail(channel, sender, kind, recipient, target, body, *args, **kwargs):
            if body.startswith("fault "):
                raise error
            return add(channel, sender, kind, recipient, target, body, *args, **kwargs)

        monkeypatch.setattr(store, "add", add_or_fail)

    return install


@pytest.fixture
def fault_notes():
    def notes(store):
        return [row for row in store.recent(limit=-1) if row["kind"] == "NOTE" and row["body"].startswith("fault ")]

    return notes


@pytest.fixture
def compact_scenario(scenario, tmp_path):
    from shlex import quote
    from dan.model.process import Result

    team, herdr, store, rt = scenario
    team.manifest = team.t.manifest = "/teams/codeteam-jj.toml"
    rt.files.ensure_folder(team.dir / "launch")
    rt.files.write(team.dir / "launch" / "a.sh", f"export CODEX_HOME={quote(str(tmp_path / 'codex-home'))}\n")
    root = tmp_path / "codex-home/plugins/cache/dan-codeteam-jj/ccdan/0.0.1"
    rt.files.ensure_folder(root)
    calls = []

    def program(request):
        calls.append(list(request.argv))
        return 0, Result(0)

    rt.ports.proc.programs["/opt/codex/bin/codex"] = program
    return team, herdr, store, rt, root, calls


@pytest.fixture
def team_inputs():
    return make_inputs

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


def _halt_team(root, v55):
    """A team at root with lanes alpha and beta and each lane's ledger file; returns it and its zone folders."""
    team = Team(*make_inputs(root, product="fake", lanes=["alpha", "beta"],
                             manifest={"repo_name": "fixture", "land": {"v55": v55}}), SAVE_PUSH_OFF)
    team.poll_s = 0
    files = team.ports.files
    for lane in ("alpha", "beta"):
        ledger = root / "workcrews" / lane / "ledger" / "orders" / "order.txt"
        files.ensure_folder(ledger.parent)
        files.write_text(ledger, "ledger contents\n")
    return team, ([root / "workcrews" / lane / f"fixture-exchange-{lane}" for lane in ("alpha", "beta")]
                  + ([root / "zwt" / lane for lane in ("alpha", "beta")] if v55 else []))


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

    files, case, runs = None, None, []

    def clean(request):
        assert request.argv == ("make", "--no-print-directory", "zone-clean")
        assert request.env["MAKEFILES"].endswith("/zone/zone.mk")
        runs.append(request)
        if case == "held":
            return 0, Result(2, b"zone-clean: held by pid 4242 (zone-tool test loop)\n")
        if case == "exit-2":
            return 0, Result(2, b"make: *** [zone-clean] Error 1\n")
        for name in ("cargo-target", "target", ".build"):
            artifact = Path(request.cwd) / name / "artifact"
            assert artifact.is_relative_to(tmp_path)
            files.remove_tree(artifact.parent)
        return 0, Result(0)

    loop.machine.proc.programs["make"] = clean
    def build(name, v55):
        nonlocal files, case
        case = name
        roots, teams, zones = [tmp_path / "halted", tmp_path / "other"], [], []
        for root in roots:
            team, team_zones = _halt_team(root, v55)
            teams.append(team)
            zones.append(team_zones)
            for zone in team_zones:
                _halt_zone(team.ports.files, zone, case == "not-own-work-tree" and zone == zones[0][0])
        files = teams[0].ports.files
        ports = commands(files=files, zone_folders=lambda team, lanes: zones[teams.index(team)],
                         someone_inside=lambda folder: case == "someone-inside" and Path(folder) == zones[0][0])
        rt = make_runtime(teams[0], log=[].append, herdr=FakeHerdr({}), store=FakeStore())
        return SimpleNamespace(roots=roots, teams=teams, zones=zones, rt=rt, commands=ports, runs=runs)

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
                                cfg=tomllib.loads(settings)), SAVE_PUSH_OFF)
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
    from dan.landing.documents.jobs import DocumentationJobs
    from dan.testing.docs_review import docs_review_scenario as scenario
    return scenario(tmp_path, monkeypatch, make_runtime, SCREEN_EMPTY, DocumentationJobs)

@pytest.fixture
def no_live_teams(tmp_path, monkeypatch):
    """No test reads the live teams/ folder: the checkout's teams/ is an empty tmp folder unless a test fills it."""
    from dan.cli import peers as peers_module
    teams = tmp_path / "teams"
    monkeypatch.setattr(peers_module, "TEAMS", teams)
    return teams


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
