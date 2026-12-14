"""Shared v2 test setup; kept together for pytest and its integration subfolder.

Past 150 lines: this is the v2/tests folder's one shared setup file (small-files rule 4)."""
import contextlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from dan.testing.stagger import Clock as Clock
from dan.testing import scheduler as loop
from dan.testing.scheduler import FakeStore
from dan.testing.scheduler_panes import FakeHerdr, owned, seed_owned as seed_owned
from dan.testing.scheduler_team import FakeTeam

# Appending preserves the existing search-path precedence used by deck tests.
sys.path.append(str(Path(__file__).resolve().parent.parent))


@pytest.fixture(autouse=True)
def isolate_model_turns(tmp_path, monkeypatch):
    monkeypatch.setenv("CODETEAM_MODEL_TURNS", str(tmp_path / "model-turns.json"))
    monkeypatch.setenv("CODETEAM_RESUME_TURN", str(tmp_path / "resume-turn.json"))


@pytest.fixture(autouse=True)
def loop_machine(tmp_path):
    loop.reset(tmp_path)


# A unit test uses for real only pure code; a case that needs anything real beyond the code under test (files,
# processes, network, timing, herdr, the build queue) belongs in integration (D281, rule 11).
# This marker skips them unless CODETEAM_TEST_GROUP=integration; zone-tool test-one passes that variable through
# to its test children (D299). unittest.skipUnless, not a pytest mark, also works when unittest runs the cases.
INTEGRATION = os.environ.get("CODETEAM_TEST_GROUP", "unit") == "integration"
WHY = "integration group only (D281); run with CODETEAM_TEST_GROUP=integration"
integration_only = unittest.skipUnless(INTEGRATION, WHY)

# The same group for a pytest module whose fixtures cross the line (real git, /bin/sh): `pytestmark =
# integration_module`. It skips before the fixtures run; integration_only on a plain function skips only after
# pytest has run them (D464).
integration_module = pytest.mark.skipif(not INTEGRATION, reason=WHY)


@contextlib.contextmanager
def isolated_git(root: Path):
    """A git repository at root, made and read with none of the user's git setup.

    For the block's duration the process environment has none of the caller's GIT_* variables (it sets only
    GIT_CONFIG_GLOBAL, GIT_CONFIG_NOSYSTEM and GIT_TEMPLATE_DIR), HOME and XDG_CONFIG_HOME point at a throwaway
    folder outside root, the global config is an empty file there, the system config is off and new
    repositories get an empty template. Code under test that copies os.environ when it runs git (v1.git) or a tool
    that runs git (cmd_halt's `make zone-clean`) runs under the same isolation, so signing, hooks and log settings
    in the user's config cannot change or break a test."""
    with tempfile.TemporaryDirectory() as home:
        config = Path(home) / "gitconfig"
        config.write_text("")
        (Path(home) / "template").mkdir()
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(HOME=home, XDG_CONFIG_HOME=home, GIT_CONFIG_GLOBAL=str(config), GIT_CONFIG_NOSYSTEM="1",
                   GIT_TEMPLATE_DIR=str(Path(home) / "template"))
        with patch.dict(os.environ, env, clear=True):
            subprocess.run(["git", "init", "-b", "main", str(root)], check=True, capture_output=True)
            for key, value in (("user.name", "t"), ("user.email", "t@example.invalid")):
                subprocess.run(["git", "-C", str(root), "config", key, value], check=True, capture_output=True)
            yield root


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


# A Claude Code screen's bottom, as herdr returns it with --format ansi (captured from the smoke team).
SCREEN_SUGGESTION = ("\x1b[0m\x1b[38;2;136;136;136m──────────────────────────── Orc-Smoke ─\x1b[0m\n"
                     "❯\xa0\x1b[0m\x1b[2mSmoke task 4\x1b[0m\n"
                     "\x1b[0m\x1b[38;2;136;136;136m──────────────────────────────────────\x1b[0m\n"
                     "  \x1b[0m\x1b[38;2;153;153;153m[Sonnet 5.5] smoke-project\x1b[0m\n")
SCREEN_TYPED = SCREEN_SUGGESTION.replace("\x1b[2mSmoke task 4", "please also check the")
SCREEN_EMPTY = SCREEN_SUGGESTION.replace("\x1b[2mSmoke task 4", "")

# The bottom of a Claude Code screen with its agent list below the input box, trimmed from two captures
# (2026-10-29, Coord-model-cost-analysis): the rules are shortened, the box, status and agent-list lines
# are as captured, lines end \r\n as herdr sends them. The shown view's row is marked ⏺ (bold), the
# others ◯ (greyed by colour, not SGR 2); `main` is the session's own conversation. In SCREEN_SUBAGENT_VIEW the pane shows
# request-lead's view: anything typed there goes to that agent, not to the session.
SCREEN_SUBAGENT_VIEW = (
    ("\x1b[0m\x1b[38;2;8;145;178m────────────────────────────────────────\x1b[0m\x1b[38;2;0;0;0m\x1b[48;2;8;145;178m Lead reviewer-replay request \x1b[0m\x1b[38;2;8;145;178m─\x1b[0m\r\n")
    + ("❯\xa0\x1b[0m\x1b[2mMessage @request-lead…\x1b[0m\r\n")
    + ("\x1b[0m\x1b[38;2;8;145;178m────────────────────────────────────────\x1b[0m\r\n")
    + ("  \x1b[0m\x1b[38;2;153;153;153m[Opus 5.5] 63k tok  $21.09  Effort: medium  Questions: 1\x1b[0m\r\n")
    + ("  \x1b[0m\x1b[38;2;153;153;153m-- INSERT --\x1b[0m \x1b[0m\x1b[38;2;255;107;128m⏵⏵ bypass permissions on\x1b[0m\x1b[38;2;153;153;153m (shift+tab to cycle) · ← 23 agents\x1b[0m\r\n")
    + ("\r\n")
    + ("\x1b[0m\x1b[38;2;153;153;153m  ◯ main\x1b[0m\r\n")
    + ("\x1b[0m\x1b[1m  ⏺ request-lead       Lead reviewer-replay request\x1b[0m" + " " * 147 + "\x1b[0m\x1b[1mwaiting\x1b[0m\r\n")
    + ("\x1b[0m\x1b[38;2;153;153;153m  └ ◯ change-reviewer\x1b[0m  \x1b[0m\x1b[38;2;153;153;153mRe-review reviewer-replay round 2\x1b[0m" + " " * 126 + "\x1b[0m\x1b[38;2;153;153;153m6m 54s · ↓ 85.2k tokens\x1b[0m")
)
SCREEN_DRAFTED_SUBAGENT_VIEW = SCREEN_SUBAGENT_VIEW.replace("\x1b[2mMessage @request-lead…", "please wait")
SCREEN_MAIN_VIEW = (
    ("\x1b[0m\x1b[38;2;136;136;136m──────────────────────────────────────── Coord-model-cost-analysis ─\x1b[0m\r\n")
    + ("❯\xa0\r\n")
    + ("\x1b[0m\x1b[38;2;136;136;136m────────────────────────────────────────\x1b[0m\r\n")
    + ("  \x1b[0m\x1b[38;2;153;153;153m[Opus 5.5] 163k tok  $25.99  Effort: medium  Questions: 1\x1b[0m\r\n")
    + ("  \x1b[0m\x1b[38;2;153;153;153m-- INSERT --\x1b[0m \x1b[0m\x1b[38;2;255;107;128m⏵⏵ bypass permissions on\x1b[0m\x1b[38;2;153;153;153m (shift+tab to cycle) · ← 23 agents\x1b[0m\r\n")
    + ("  \r\n")
    + ("\x1b[0m\x1b[1m  ⏺ main\x1b[0m\r\n")
    + ("\x1b[0m\x1b[38;2;153;153;153m  ◯ request-lead (+1)  Lead calibrate-candidates" + " " * 150 + "waiting\x1b[0m\r\n")
    + ("\x1b[0m\x1b[38;2;153;153;153m  ◯ request-lead (+1)\x1b[0m  \x1b[0m\x1b[38;2;153;153;153mLead normcost-pushed\x1b[0m" + " " * 155 + "\x1b[0m\x1b[38;2;153;153;153mwaiting\x1b[0m")
)


class AgentListPane:
    """A pane showing request-lead's view, with an optional number of footer pills.

    Live checks cover one pill: down selects it, which no reader sees; the next down selects main, up moves toward
    main, enter opens main with the list focused, and esc returns focus to the box. Multiple pills are modelled;
    with no pills, down entering the list at the shown row is also modelled, not live-checked.
    SCREEN_DRAFTED_SUBAGENT_VIEW has the same list with unsent text in the input box."""

    ROWS = {SCREEN_SUBAGENT_VIEW: ("  ◯ main", "  ⏺ request-lead", "  └ ◯ change-reviewer"),
            SCREEN_DRAFTED_SUBAGENT_VIEW: ("  ◯ main", "  ⏺ request-lead", "  └ ◯ change-reviewer"),
            SCREEN_MAIN_VIEW: ("  ⏺ main",)}
    SHOWN = {SCREEN_SUBAGENT_VIEW: 1, SCREEN_DRAFTED_SUBAGENT_VIEW: 1, SCREEN_MAIN_VIEW: 0}

    def __init__(self, pills=0):
        self.base, self.focus = SCREEN_SUBAGENT_VIEW, None      # focus: the selected row's index, None in the box
        self.pills, self.pill_focus = pills, 0

    def press(self, key):
        last = len(self.ROWS[self.base]) - 1
        if key == "down":
            if self.focus is None and self.pill_focus < self.pills:
                self.pill_focus += 1
            elif self.focus is None:
                self.focus = 0 if self.pills else self.SHOWN[self.base]
            else:
                self.focus = min(self.focus + 1, last)
        elif key == "up" and self.focus is not None:
            self.focus = max(self.focus - 1, 0)
        elif key == "enter" and self.focus == 0:
            self.base = SCREEN_MAIN_VIEW
        elif key == "esc":
            self.focus, self.pill_focus = None, 0
        return self.screen()

    def screen(self):
        if self.focus is None:
            return self.base
        row = self.ROWS[self.base][self.focus]
        return self.base.replace(row, "❯ " + row[2:], 1)


class ExitDialogPane:
    """A background-work exit dialog whose digit keys close it or leave it unchanged."""

    def __init__(self, selected, mode):
        self.mode = mode
        rows = ("1. Exit and stop tasks", "2. Move to background and exit", "3. Stay")
        choices = "\n".join(f"  {'❯' if i == selected else ' '} {row}" for i, row in enumerate(rows, 1))
        self.text = ("  Background work is running\n  The following will stop when you exit:\n\n"
                     "  agent · request-lead …\n\n" + choices + "\n\n  Enter to confirm · Esc to cancel\n")

    def screen(self):
        return self.text

    def press(self, key):
        if key in ("1", "2", "3") and self.mode == "close":
            self.text = "❯ "
        return self.text


BG_TOOL_USE = (b'{"type":"tool_use","id":"toolu_01XYN4DX2qMzXJ3yUvuGH1zj","name":"Agent",'
               b'"input":{"description":"Preflight flagged-lane filter","run_in_background":true,'
               b'"prompt":"Preflight the work order"}}')
BG_TOOL_ERROR = (b'{"type":"tool_result","content":"Agent type \'preflight-checker\' not found.",'
                 b'"is_error":true,"tool_use_id":"toolu_01XYN4DX2qMzXJ3yUvuGH1zj"}')
BG_CALL = (b'{"type":"assistant","timestamp":"2026-12-02T14:46:51.668Z","message":{"content":['
           + BG_TOOL_USE + b']}}')
BG_ERROR = (b'{"type":"user","timestamp":"2026-12-02T14:46:52.443Z","message":{"content":['
            + BG_TOOL_ERROR + b']}}')
BG_BLOB_CALL = b'{"type":"api-request-blob","message":{"content":[' + BG_TOOL_USE + b']}}'
BG_BLOB_ERROR = b'{"type":"api-request-blob","message":{"content":[' + BG_TOOL_ERROR + b']}}'
BG_STARTED = (b'{"type":"user","message":{"content":[{"type":"tool_result",'
              b'"tool_use_id":"toolu_01XYN4DX2qMzXJ3yUvuGH1zj","content":"Started in background"}]}}')
BG_NOTIFICATION = (b'{"type":"user","message":{"content":"<task-notification>'
                   b'<tool-use-id>toolu_01XYN4DX2qMzXJ3yUvuGH1zj</tool-use-id>'
                   b'<status>completed</status></task-notification>"}}')


def _record(kind, stamp, content=None, **extra):
    """One Claude Code transcript record, with the fields transcript_state reads."""
    r = {"type": kind, "timestamp": stamp, **extra}
    if content is not None:
        r["message"] = {"content": content}
    return r


def _jsonl(path, rows, mode="w"):
    data = "".join(json.dumps(r) + "\n" for r in rows)
    if mode == "a":
        loop.files.append(path, data)
    else:
        loop.write(path, data)


# A long typed prompt as Claude Code 2.1.307 records it: wrapped in a pasted_content tag.
WRAPPED_PROMPT = ('<pasted_content id="189a"> [codeteam] 2 messages for you, oldest first:\n\n'
                  '#1 REQUEST from Orc to Coord-a:\nfirst\n\n#2 NOTE from Kong to Coord-a:\nsecond\n</pasted_content>')


# The loop's rules (scheduler.plan) on the three sessions most plan tests use, and what its actions did.
from dan.scheduler.plan import plan  # noqa: E402
from dan.team.team import Team
from dan.testing.team import team_inputs as make_inputs


@pytest.fixture
def team_inputs():
    return make_inputs


NOW = 1_000_000.0
S = [("orc", "staff"), ("a", "lane"), ("b", "lane")]


def P(**kw):
    # gather_s=0 unless a test is about gathering: these tests are about the other rules.
    base = dict(sessions=S, status={}, pending={}, st={}, now=NOW, cap=16, swap_idle_min=20, blocked_alert_min=2,
                gather_s=0)
    base.update(kw)
    return plan(**base)


def delivered(acts, key):
    return [a[2] for a in acts if a[0] == "deliver" and a[1] == key]


class DiskTeam(Team, FakeTeam):
    """Exercise Team state operations against a private file store and seat source."""

    def __init__(self, d, keys):
        FakeTeam.__init__(self, d, keys)
        _, self.settings, self.ports = make_inputs(self.dir)
        self.ports.seats.inbox = self.t.inbox
        self.team_json = self.ports.seats.team_json
        self.home = self.dir
        self.data = self.ports.seats.data

    sessions = FakeTeam.sessions
    session = FakeTeam.session
    held = FakeTeam.held
    write_launch_script = FakeTeam.write_launch_script
    cap = 16

    def keep_awake(self):
        return set()


@contextlib.contextmanager
def real_store():
    """A fresh SQLite store closed before its temporary directory is removed."""
    from codeteam2.store import Store

    with tempfile.TemporaryDirectory() as d:
        store = Store(Path(d) / "m.db")
        try:
            yield store
        finally:
            store.db.close()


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
    root.mkdir()
    (root / "team.toml").write_text(
        f'product = "fake"\nrepo = {json.dumps(str(root / "repo"))}\n'
        f'worktree_root = {json.dumps(str(root))}\nrepo_name = "fixture"\nbase = "main"\n'
        '[[lanes]]\nname = "alpha"\npath = "."\n[[lanes]]\nname = "beta"\npath = "."\n'
        f'[land]\nv55 = {str(v55).lower()}\n')
    from codeteam2.program import open_team
    team = open_team(root / "team.toml")
    team.poll_s = 0
    (team.home / "team.json").write_text(json.dumps({"lanes": {"alpha": {"path": "."}, "beta": {"path": "."}}}))
    for lane in ("alpha", "beta"):
        ledger = root / "workcrews" / lane / "ledger" / "orders" / "order.txt"
        ledger.parent.mkdir(parents=True, exist_ok=True)
        ledger.write_bytes(b"ledger contents\n")
    return team, ([root / "workcrews" / lane / f"fixture-exchange-{lane}" for lane in ("alpha", "beta")]
                  + ([root / "zwt" / lane for lane in ("alpha", "beta")] if v55 else []))


def _halt_zone(zone, enclosed):
    """zone with tracked source.txt and build output. Enclosed: the repo is at the zone's parent, which gets build
    output too."""
    zone.mkdir(parents=True)
    (zone / "source.txt").write_bytes(b"tracked source\n")
    loop.machine.git.init(str(zone.parent if enclosed else zone))
    for place in (zone, zone.parent) if enclosed else (zone,):
        for output in ("cargo-target", "target", ".build"):
            (place / output).mkdir()
            (place / output / "artifact").write_bytes(b"build output\n")


@pytest.fixture
def halt_teams(tmp_path, monkeypatch):
    """Team records are scoped to tmp_path. Git, processes, store and clock share the loop machine."""
    from dataclasses import replace
    from codeteam2.command_ports import command_ports
    from dan.model.process import Result

    def clean(request):
        assert request.argv == ("make", "--no-print-directory", "zone-clean")
        assert request.env["MAKEFILES"].endswith("/zone/zone.mk")
        for name in ("cargo-target", "target", ".build"):
            artifact = Path(request.cwd) / name / "artifact"
            assert artifact.is_relative_to(tmp_path)
            artifact.unlink()
            artifact.parent.rmdir()
        return 0, Result(0)

    loop.machine.proc.programs["make"] = clean
    def build(case, v55):
        roots, teams, zones = [tmp_path / "halted", tmp_path / "other"], [], []
        for root in roots:
            team, team_zones = _halt_team(root, v55)
            teams.append(team)
            zones.append(team_zones)
        for zone in [zone for team_zones in zones for zone in team_zones]:
            # not-own-work-tree: the halted team's first zone sits inside a repo at its lane folder.
            _halt_zone(zone, case == "not-own-work-tree" and zone == zones[0][0])
        ports = replace(command_ports(), clock=loop.clock, proc=loop.machine.proc, git=loop.machine.git,
                              someone_inside=lambda folder: case == "someone-inside" and Path(folder) == zones[0][0])
        rt = make_runtime(teams[0], log=[].append, herdr=FakeHerdr({}), store=FakeStore())
        return SimpleNamespace(roots=roots, teams=teams, zones=zones, rt=rt, commands=ports)

    return build


class KilledStartSetup:
    def setUp(self):
        self.team = DiskTeam(loop.root, ["a", "b"])
        self.team.render_roles = lambda: None
        self.team.approve_dirs = lambda warn=None: 0
        self.team.halted = lambda: False
        for s in self.team.sessions():
            s.kind = "staff"
        self.herdr = FakeHerdr({"a": "absent", "b": "absent"})
        self.herdr.ensure_server = lambda _: False
        self.store = FakeStore()
        self.logs = []
        self.rt = make_runtime(self.team, log=self.logs.append, herdr=self.herdr, store=self.store)
        self.rt.workspace = lambda create=True: "w1"


def review_patrol_team(tmp_path):
    """A one-session team (kong, shown as Kong) set up for patrol's review requests."""
    team = DiskTeam(tmp_path, ["kong"])
    team.patrol_min = 30
    team.manifest = team.t.manifest = "/m/team.toml"
    team.t.m = {}
    team.session("kong").display = "Kong"
    return team


@pytest.fixture
def bind_patrol():
    def bind(team):
        team.ports.files.ensure_folder(team.dir)
    return bind


@pytest.fixture
def outside_home_backporter(tmp_path):
    """A builder: build(mtime) writes a demo manifest whose Backporter's home sits outside the team root (root itself
    is not created), with one transcript (5 input, 9 output tokens) dated mtime in that home's project folder."""
    sys.path.append(str(Path(__file__).resolve().parent.parent / "tools"))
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
    sys.path.append(str(Path(__file__).resolve().parent.parent / "tools"))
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
def patrol_case(tmp_path, monkeypatch):
    """A demo team builder and a real message store under a temporary HOME."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    root = tmp_path / "team"
    manifest = tmp_path / "demo.toml"

    def build(enabled):
        manifest.write_text(
            f'product = "demo"\nrepo = {json.dumps(str(tmp_path / "repo"))}\nrepo_name = "demo"\nbase = "main"\n'
            f'worktree_root = {json.dumps(str(root))}\n'
            '[[assistants]]\nname = "Designer-Demo"\nrole = "designer"\ntier = "design"\n'
            '[[lanes]]\nname = "core"\npath = "."\n'
            f'[v2]\nstatus_lists = {str(enabled).lower()}\npatrol_min = 30\n'
        )
        from codeteam2.program import open_team
        team = open_team(manifest)
        (team.home / "team.json").write_text(json.dumps({"product": "demo", "lanes": {"core": {"path": "."}}}))
        return team

    with real_store() as store:
        yield build, store


@pytest.fixture
def lists_case(tmp_path, monkeypatch):
    """Exercise CLI parsing and output with the team's private clock, files, panes and mailbox."""
    import tomllib

    from codeteam2 import cli
    from dan.fakes.mailstore import FakeMailStore
    from dan.fakes.panes import FakePanes
    from dan.testing.team import write_tasks

    def build(settings, tasks):
        team = Team(*make_inputs(tmp_path, lanes=["alpha"], assistants={"designer": {"role": "designer"}},
                                cfg=tomllib.loads(settings)))
        clock = team.ports.clock
        write_tasks(team.ports, tasks)
        monkeypatch.setattr(cli, "Team", lambda manifest: team)
        runtime = cli.Runtime
        monkeypatch.setattr(cli, "Runtime", lambda team, log: runtime(
            team, log=log, herdr=FakePanes(clock), store=FakeMailStore(clock)))
        return team.manifest

    return build


# Modelled, not captured: Claude Code 2.1.328's component line order, with ANSI SGR and CRLF as herdr sends them.
PERMISSION_COMMAND = "bash -c 'rm -rf /tmp/scratch'"
SCREEN_PERMISSION = (
    "\x1b[33m╭─────────────────────────────────────────────────╮\x1b[0m\r\n"
    "│  Bash command\r\n"
    "│  \x1b[2mRemove the scratch folder\x1b[0m\r\n"
    f"│  {PERMISSION_COMMAND}  \r\n"
    "│  Dangerous rm operation not ruled out\r\n"
    "│  Do you want to proceed?\r\n"
    "│  \x1b[36m❯ 1. Yes\x1b[0m\r\n"
    "│    2. No, and tell Claude what to do differently (esc)\r\n"
    "╰─────────────────────────────────────────────────╯\r\n"
    "  Esc to cancel\r\n"
)
SCREEN_PERMISSION_THREE = SCREEN_PERMISSION.replace(
    "│    2. No,", "│    2. Yes, and don't ask again for rm commands in /tmp\r\n"
                   "│    3. No,"
)
SCREEN_PERMISSION_FITTED = SCREEN_PERMISSION.replace("Bash command", "Run command")
SCREEN_PERMISSION_NO_COMMAND = (SCREEN_PERMISSION.replace("Bash command", "Tool permission")
                                .replace("│  \x1b[2mRemove the scratch folder\x1b[0m\r\n", "")
                                .replace(f"│  {PERMISSION_COMMAND}  \r\n", ""))
SCREEN_PERMISSION_QUOTED = "Earlier this dialog appeared:\r\n" + SCREEN_PERMISSION + "\r\n" + SCREEN_EMPTY


class PermissionPromptPane:
    """Model a digit closing, selecting (Enter closes), selecting with the dialog still shown after Enter
    (select-stays), or leaving a permission dialog unchanged."""

    def __init__(self, text, mode):
        self.text, self.mode = text, mode

    def screen(self):
        return self.text

    def press(self, key):
        if self.mode == "unchanged":
            return self.text
        if key == "esc" or key == "enter" and self.mode == "select":
            self.text = SCREEN_EMPTY
        elif key in ("1", "2", "3") and self.mode == "close":
            self.text = SCREEN_EMPTY
        elif key in ("1", "2", "3") and self.mode in ("select", "select-stays"):
            self.text = self.text.replace("❯ 1.", "  1.").replace(f"   {key}.", f" ❯ {key}.")
        return self.text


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


def loop_screen():
    from dan.screen import reader as screen
    from dan.screen.own_paste import own_paste
    from dan.screen.permission_prompt import QUESTION

    return SimpleNamespace(screen=screen, own_paste=own_paste, question=QUESTION)


def make_runtime(team, log=print, herdr=None, store=None, transport=None, clock=None):
    from dataclasses import replace
    from dan.fakes.panes import FakePanes
    from dan.scheduler.runtime import Runtime
    from dan.program.mirror import PUSH_THEN_SWEEP
    from codeteam2.transport import PromptTransport
    from dan.fakes.net import FakeNet

    panes = herdr or FakePanes(clock or loop.clock)
    ports = loop.scheduler_ports(
        panes=panes, store=store or FakeStore(), transport=transport or PromptTransport(panes),
        readings=loop_screen(), docs_queue=lambda: SimpleNamespace(docs_next=lambda _: None, docs_review_on=lambda _: False),
        disk_free_gib=lambda _: 100.0, net=FakeNet(clock or loop.clock),
        open_team=lambda _: team, model_turns=lambda: loop.model_turns,
        resume_turn=lambda: loop.root / "resume-turn.json", context=loop.context.get, child_env=dict, mirror_script=PUSH_THEN_SWEEP)
    if clock is not None:
        ports = replace(ports, clock=clock)
    if isinstance(getattr(team, "dir", None), Path):
        ports.files.ensure_folder(team.dir)
    return Runtime(team, ports, log)


@pytest.fixture
def docs_review_scenario(tmp_path, monkeypatch):
    from dan.testing.docs_review import docs_review_scenario as scenario
    return scenario(tmp_path, monkeypatch, make_runtime, SCREEN_EMPTY)


def deck_inputs():
    """Fixture trees use the program readers with process, volume and clock inputs under test control."""
    from dataclasses import replace
    from codeteam2.deck_ports import deck_ports
    from dan.fakes.panes import FakePanes
    return replace(deck_ports(), disk_free_gib=volume_reading, proc=loop.machine.proc, clock=loop.clock,
                   open_panes=lambda session: FakePanes(loop.clock))


def volume_reading(path):
    return 100.0


@pytest.fixture
def no_live_teams(tmp_path, monkeypatch):
    """No test reads the live teams/ folder: the checkout's teams/ is an empty tmp folder unless a test fills it."""
    from dan.cli import peers as peers_module
    teams = tmp_path / "teams"
    monkeypatch.setattr(peers_module, "TEAMS", teams)
    return teams
