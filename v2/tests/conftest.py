"""Shared v2 test setup; kept together for pytest and its integration subfolder.

Past 150 lines: this is the v2/tests folder's one shared setup file (small-files rule 4)."""
import contextlib
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

# Appending preserves the existing search-path precedence used by deck tests.
sys.path.append(str(Path(__file__).resolve().parent.parent))


@pytest.fixture(autouse=True)
def isolate_model_turns(tmp_path, monkeypatch):
    monkeypatch.setenv("CODETEAM_MODEL_TURNS", str(tmp_path / "model-turns.json"))
    monkeypatch.setenv("CODETEAM_RESUME_TURN", str(tmp_path / "resume-turn.json"))


@pytest.fixture(autouse=True)
def fake_disk_free(monkeypatch):
    """The loop's disk check reads free space through a real osascript spawn (share's disk_free_gib), once on the
    first tick of every Runtime whose team keeps the default disk_check_s, as a real Team does. 100 GiB is above
    every warning and re-arm level, so no tick logs a disk line; test_disk_watch patches its own values over this."""
    monkeypatch.setattr("codeteam2.scheduler.runtime_disk_watch.disk_free_gib", lambda _path: 100.0)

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


class Clock:
    def __init__(self):
        self.t = 1000.0
        self.sleeps = []

    def now(self):
        return self.t

    def sleep(self, s):
        self.sleeps.append(s)
        self.t += s


@pytest.fixture
def docs_review_scenario(tmp_path, monkeypatch):
    from unittest.mock import Mock
    from codeteam2 import scheduler
    from codeteam2.scheduler import Runtime, runtime_docs_review

    def scenario(case, land):
        key = "reviewer-b" if case == "custom-seat" else "docs-review"
        names = ["docs-review", "reviewer-b"] if case == "custom-seat" else ["docs-review"]
        team = FakeTeam(tmp_path, names)
        for name in names:
            team.session(name).kind = "staff"
            team.session(name).display = name
        team.t.m = {"land": land, "seats": {"docs_review": "reviewer-b"} if case == "custom-seat" else {}}
        herdr = FakeHerdr({name: "absent" for name in names})
        herdr.screen = SCREEN_EMPTY
        store, clock, logs = FakeStore(), Clock(), []
        st = team.state = {"_docs": {"sentinel": "untouched"}}
        status = {name: "absent" for name in names}
        rt = Runtime(team, log=logs.append, herdr=herdr, store=store)
        monkeypatch.setattr(scheduler, "ts", clock.now)
        rows = []
        if case in ("setting-off", "reader-missing", "reader-missing-off", "history-skipped"):
            rows.append({"id": 1, "commit": "c0ffee1", "squash": "sq1", "time": "2026-12-01T00:00:00Z"})
        if case == "history-skipped":
            rows.append({"id": 2, "commit": "c0ffee2", "squash": "sq2", "time": "2026-12-02T00:00:00Z"})
        record = Mock()
        queue = SimpleNamespace(docs_review_on=lambda m: (m.get("land") or {}).get("docs_review") is True,
                                record_docs_review=record)
        if case not in ("reader-missing", "reader-missing-off"):
            queue.docs_landed = Mock(return_value=rows)
        monkeypatch.setattr(runtime_docs_review, "load_docs_queue", Mock(return_value=queue))
        ctx = SimpleNamespace(key=key, herdr=herdr, store=store, logs=logs, st=st, record=record)

        def tick(count=1):
            for _ in range(count):
                rt.docs_review(status, st, clock.now())
                clock.t += 1

        if case == "fix-and-docs":
            st["_docs_review"] = {"high_water": 0}
            rows.extend([
                {"id": 1, "commit": "f1", "squash": "fix-sq", "kind": "fix"},
                {"id": 2, "commit": "c0ffee1", "squash": "sq1", "kind": "docs"},
            ])
            tick()
            yield ctx
            return
        tick(2)
        yield ctx
        if case in ("setting-off", "reader-missing", "reader-missing-off"):
            return
        if case == "history-skipped":
            status["docs-review"] = "idle"
            st["docs-review"] = {"first_turn_seen": True, "awaiting_turn": False}
            herdr.births["docs-review"] = 1000.0
            owned(herdr, st, "docs-review")
            tick(2)
            yield ctx
            rows.append({"id": 3, "commit": "c0ffee3", "squash": "sq3", "time": "2026-12-03T00:00:00Z"})
            tick()
            yield ctx
            return
        if case == "fix-then-docs":
            rows.append({"id": 1, "commit": "f1", "squash": "fix-sq", "time": "2026-12-01T00:00:00Z", "kind": "fix"})
            tick()
            yield ctx
        rows.append({"id": 2 if case == "fix-then-docs" else 1, "commit": "c0ffee1", "squash": "sq1",
                     "time": "2026-12-01T00:00:00Z"})
        if case in ("fix-then-docs", "fix-last"):
            rows[-1]["kind"] = "docs"
        if case == "second-waits":
            rows.append({"id": 2, "commit": "c0ffee2", "squash": "sq2", "time": "2026-12-02T00:00:00Z"})
        tick(2)
        yield ctx
        status[key] = "idle"
        st[key].update(first_turn_seen=True, awaiting_turn=False)
        owned(herdr, st, key)
        tick()
        yield ctx
        status[key] = "working"
        clock.t += 1
        tick(2)
        yield ctx
        status[key] = "idle"
        st[key]["awaiting_turn"] = False
        clock.t += 1
        tick()
        yield ctx
        if case == "fix-last":
            rows.append({"id": 2, "commit": "f2", "squash": "fix-sq", "time": "2026-12-02T00:00:00Z", "kind": "fix"})
        clock.t += 1
        tick()
        yield ctx

    return scenario


@pytest.fixture
def docs_dispatch(tmp_path: Path):
    from codeteam2.scheduler import Runtime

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
            rt = Runtime(team, log=logs.append, herdr=herdr, store=store)
            return SimpleNamespace(team=team, store=store, rt=rt, logs=logs, herdr=herdr)

        clock, starts, deliveries = Clock(), [], []
        rt = Runtime(team, log=logs.append, herdr=FakeHerdr({}), store=store, transport=object())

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


class FakeHerdr:
    """A herdr stand-in with one workspace, labelled agents and a readable, interactive screen."""

    def __init__(self, agents):
        self.status = dict(agents)          # agent name -> status
        self.pids = {name: 4100 + i for i, name in enumerate(agents)}
        self.births = {}
        self.prompts = []                   # (agent, text)
        self.refuse = None
        self.runs = []                      # (pane, command) typed by pane_run
        self.notified = []                  # (title, body) of every notify to Bob
        self.seqs = {}                      # agent name -> its state_change_seq (default 1)
        self.list_calls = 0
        self.get_calls = []
        self.pane_calls = []
        self.workspace_closes = []
        self.keys = []                      # (agent, key) of every agent_send_keys
        self.pane = None                    # a pane model: keys change self.screen as it answers
        self.reads = []                     # texts agent_read returns, one per call, before self.screen
        self.fail_after_1 = None            # "read" or "enter": that herdr call raises once "1" was sent

    def _fails(self, call):
        if self.fail_after_1 == call and any(k == "1" for _, k in self.keys):
            from codeteam2.herdr import HerdrError
            raise HerdrError("pane gone")

    def agent_send_keys(self, target, *keys):
        for k in keys:
            if k == "enter":
                self._fails("enter")
            self.keys.append((target, k))
            if self.pane:
                self.screen = self.pane.press(k)

    def workspaces(self):
        return [{"workspace_id": "w1", "label": "fake"}]

    def workspace_close(self, ws):
        self.workspace_closes.append(ws)

    def panes(self, ws=None):
        self.pane_calls.append(ws)
        return [{"pane_id": f"p-{n}", "label": n, "tab_id": "t1"} for n in self.status]

    completions = {}

    def _agent_rows(self):
        return [{"pane_id": f"p-{n}", "workspace_id": "w1", "name": n, "agent_status": s,
                 "state_change_seq": self.seqs.get(n, 1),
                 "completion_seq": self.completions.get(n), "terminal_id": f"t-{n}"}
                for n, s in self.status.items() if s != "absent"]

    def agents(self):
        self.list_calls += 1
        return self._agent_rows()

    def agent_get(self, target):
        from codeteam2.herdr import HerdrError
        self.get_calls.append(target)
        for row in self._agent_rows():
            if row["pane_id"] == target:
                return row
        raise HerdrError("agent_not_found")

    def agent_identity(self, target):
        return {"pid": self.pids[target], "birth": self.births.get(target)}

    def agent_prompt(self, target, text, **_):
        from codeteam2.herdr import HerdrError
        if self.refuse:
            raise HerdrError(self.refuse)
        self.prompts.append((target, text))

    def pane_metadata(self, *a, **k):
        # Every sidebar update, as (args, kwargs): tests read the tokens sent for a pane.
        if self.metadata is None:
            self.metadata = []
        self.metadata.append((a, k))
        return {}

    metadata = None

    def notify(self, *a, **k):
        self.notified.append(a)

    def agent_rename(self, *a):
        return {}

    screen = None                           # agent_screen returns None when nothing is readable

    def agent_screen(self, target, lines=40):
        return self.screen

    def agent_read(self, target, lines=60):
        self._fails("read")
        return self.reads.pop(0) if self.reads else self.screen or ""

    def pane_run(self, pane, command):
        from codeteam2 import scheduler

        self.runs.append((pane, command))
        name = pane.removeprefix("p-")
        if name in self.status:
            self.births[name] = scheduler.ts()

    def pane_rename(self, *a):
        return {}

    closed = None

    def pane_close(self, pane):
        (self.closed if self.closed is not None else setattr(self, "closed", []) or self.closed).append(pane)
        return {}


def owned(herdr, st, key):
    st[key]["identity"] = herdr.agent_identity(key)


def seed_owned(herdr, team):
    st = team.load_state()
    for session in team.sessions():
        herdr.births[session.agent] = 1000.0
        st.setdefault(session.key, {})
        owned(herdr, st, session.key)
    team.save_state(st)


class FakeStore:
    """The message store's calls that tick and deliver make, over rows in a dict (store.Store's semantics,
    no SQLite). Rows come back as copies, as the real store's fetched rows are snapshots."""

    TS = "2026-11-09T12:00:00+00:00"

    def __init__(self):
        self.rows = {}

    def add(self, channel, sender, kind, recipient, target, body, ride=False):
        mid = len(self.rows) + 1
        self.rows[mid] = {"id": mid, "ts": self.TS, "channel": channel, "sender": sender, "kind": kind.upper(),
                          "recipient": recipient, "target": target, "body": body, "ride": 1 if ride else 0,
                          "state": "queued", "attempts": 0, "flags": 0, "note": None, "delivered_at": None}
        return mid

    def get(self, mid):
        row = self.rows.get(mid)
        return dict(row) if row else None

    def pending(self, target=None, held=False):
        states = ("queued", "held") if held else ("queued",)
        return [dict(r) for _, r in sorted(self.rows.items())
                if r["state"] in states and (not target or r["target"] == target)]

    def mark(self, mid, state, note=None, flags=0, only_from=None):
        row = self.rows.get(mid)
        if row is None or (only_from is not None and row["state"] != only_from):
            return False
        if state != "queued":
            row["attempts"] += 1
        if state == "delivered":
            row["delivered_at"] = self.TS
        row.update(state=state, note=note, flags=row["flags"] | flags)
        return True

    def settle_held(self, target, mids, note):
        settled = [m for m in sorted(mids) if m in self.rows
                   and self.rows[m]["target"] == target and self.rows[m]["state"] == "held"]
        for m in settled:
            self.rows[m].update(state="delivered", delivered_at=self.TS, note=note)
        return settled

    def release(self, target, note):
        back = [m for m, r in sorted(self.rows.items()) if r["target"] == target and r["state"] == "held"]
        for m in back:
            self.rows[m].update(state="queued", note=note)
        return back


class FakePath:
    """A team directory with nothing in it: every path under it is itself, absent, and writes go nowhere."""

    def __truediv__(self, _name):
        return self

    def exists(self):
        return False

    def is_dir(self):
        return False

    def write_text(self, _text):
        return None

    def replace(self, _target):
        return None


class FakeTeam:
    def __init__(self, d, keys):
        self.dir = Path(d)
        self.product = "fake"
        self.herdr_session = "test"
        self.cfg = {}
        self.cap, self.swap_idle_min, self.blocked_alert_min, self.poll_s, self.gather_s = 16, 20, 2, 2, 0
        self.disk_check_s = 0       # 0 turns the loop's disk check off; test_disk_watch covers it
        self.t = SimpleNamespace(manifest="/m.toml", inbox=lambda k: self.dir / "no-inbox" / k,
                                 m={"seats": {"orchestrator": "Orc-Fake"}},
                                 orc_name=lambda: "Orc-Fake", root=self.dir)
        self._sessions = [SimpleNamespace(key=k, display=f"Coord-{k}", kind="lane", agent=k, cwd=self.dir)
                          for k in keys]
        self.state = {}

    def sessions(self):
        return self._sessions

    def load_state(self):
        return self.state

    def _read_state(self):
        return self.state

    def save_state(self, st, base=None):
        self.state = st

    def state_lock(self):
        return contextlib.nullcontext()

    def _write_state(self, st):
        self.state = st

    def update_state(self, key, fields):
        self.state.setdefault(key, {}).update(fields)

    def session(self, name):
        return next((s for s in self._sessions if name in (s.key, s.display, s.agent)), None)

    def held(self, key):
        return False

    launched = None

    def write_launch_script(self, s, resume_sid=None, mail=None):
        self.launched = (s.key, mail)
        return self.dir / "launch.sh", "sid-1"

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
    with open(path, mode) as f:
        f.write("".join(json.dumps(r) + "\n" for r in rows))


# A long typed prompt as Claude Code 2.1.307 records it: wrapped in a pasted_content tag.
WRAPPED_PROMPT = ('<pasted_content id="189a"> [codeteam] 2 messages for you, oldest first:\n\n'
                  '#1 REQUEST from Orc to Coord-a:\nfirst\n\n#2 NOTE from Kong to Coord-a:\nsecond\n</pasted_content>')


# The loop's rules (scheduler.plan) on the three sessions most plan tests use, and what its actions did.
from codeteam2.scheduler import plan  # noqa: E402
from codeteam2.team import Team  # noqa: E402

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
    """Real state-file operations, with session and launch setup kept in memory."""

    __init__ = FakeTeam.__init__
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
def exit_dialog_setup():
    from codeteam2.scheduler import Runtime

    with real_store() as store:
        team = DiskTeam(store.path.parent, ["extract"])
        team.t.home = team.dir
        team.render_roles = lambda: None
        herdr = FakeHerdr({"extract": "idle"})
        logs = []
        rt = Runtime(team, log=logs.append, herdr=herdr, store=store)
        yield SimpleNamespace(team=team, herdr=herdr, store=store, rt=rt, logs=logs,
                              session=team.sessions()[0])


def _halt_team(root, v55):
    """A team at root with lanes alpha and beta and each lane's ledger file; returns it and its zone folders."""
    root.mkdir()
    (root / "team.toml").write_text(
        f'product = "fake"\nrepo = {json.dumps(str(root / "repo"))}\n'
        f'worktree_root = {json.dumps(str(root))}\nrepo_name = "fixture"\nbase = "main"\n'
        '[[lanes]]\nname = "alpha"\npath = "."\n[[lanes]]\nname = "beta"\npath = "."\n'
        f'[land]\nv55 = {str(v55).lower()}\n')
    team = Team(root / "team.toml")
    team.poll_s = 0
    team.t.team_file.write_text(json.dumps({"lanes": {"alpha": {"path": "."}, "beta": {"path": "."}}}))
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
    subprocess.run(["git", "init", "-q"], cwd=zone.parent if enclosed else zone, check=True, capture_output=True)
    subprocess.run(["git", "add", "source.txt"], cwd=zone, check=True)
    subprocess.run(["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@local", "commit", "-qm", "source"],
                   cwd=zone, check=True, capture_output=True)
    for place in (zone, zone.parent) if enclosed else (zone,):
        for output in ("cargo-target", "target", ".build"):
            (place / output).mkdir()
            (place / output / "artifact").write_bytes(b"build output\n")


@pytest.fixture
def halt_teams(tmp_path, monkeypatch):
    """build(case, v55): two teams ("halted", "other") with lanes alpha and beta, each lane's ledger file, and in each
    zone tracked source.txt and build output, each zone its own repo except in not-own-work-tree; the halted team
    gets a real Runtime with no session in herdr. Git runs under isolated_git for the whole test, its scratch repo
    beside the team roots. Faked: herdr (FakeHerdr, no agents) and v1._someone_inside (the process table); the store
    is real."""
    from codeteam2.scheduler import Runtime
    from codeteam2.team.load_v1 import v1

    def build(case, v55):
        roots, teams, zones = [tmp_path / "halted", tmp_path / "other"], [], []
        for root in roots:
            team, team_zones = _halt_team(root, v55)
            teams.append(team)
            zones.append(team_zones)
        for zone in [zone for team_zones in zones for zone in team_zones]:
            # not-own-work-tree: the halted team's first zone sits inside a repo at its lane folder.
            _halt_zone(zone, case == "not-own-work-tree" and zone == zones[0][0])
        monkeypatch.setattr(v1, "_someone_inside",
                            lambda folder: case == "someone-inside" and Path(folder) == zones[0][0])
        rt = Runtime(teams[0], log=[].append, herdr=FakeHerdr({}), store=store)
        return SimpleNamespace(roots=roots, teams=teams, zones=zones, rt=rt)

    with isolated_git(tmp_path / "scratch"), real_store() as store:
        yield build


class KilledStartSetup:
    def setUp(self):
        import tempfile
        from codeteam2 import cli
        from codeteam2.scheduler import Runtime
        from codeteam2.store import Store

        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.team = DiskTeam(self.d.name, ["a", "b"])
        self.team.render_roles = lambda: None
        self.team.approve_dirs = lambda warn=None: 0
        self.team.halted = lambda: False
        for s in self.team.sessions():
            s.kind = "staff"
        self.herdr = FakeHerdr({"a": "absent", "b": "absent"})
        self.herdr.ensure_server = lambda _: False
        self.store = Store(Path(self.d.name) / "m.db")
        self.addCleanup(self.store.db.close)
        self.logs = []
        self.rt = Runtime(self.team, log=self.logs.append, herdr=self.herdr, store=self.store)
        self.rt.workspace = lambda create=True: "w1"
        self.cmd_up = cli.cmd_up
        self.args = SimpleNamespace(if_was_up=False, loop_only=False, targets=[], resume=False, no_loop=True)


def review_patrol_team(tmp_path):
    """A one-session team (kong, shown as Kong) set up for patrol's review requests."""
    team = DiskTeam(tmp_path, ["kong"])
    team.patrol_min = 30
    team.manifest = team.t.manifest = "/m/team.toml"
    team.t.m = {}
    team.t.team_file = tmp_path / "team.json"
    team.t.team_file.write_text(json.dumps({"lanes": {}}))
    team.session("kong").display = "Kong"
    return team


def write_review(land, wo, reviewers, requested, stage=3, state="pending"):
    """Write land/reviews/<wo>.json, a review request record; requested is an ISO time string."""
    row = {"wo": wo, "zone": "eventlog", "reviewers": reviewers, "requested": requested, "state": state}
    if stage is not None:
        row["stage"] = stage
    (land / "reviews").mkdir(parents=True, exist_ok=True)
    (land / "reviews" / f"{wo}.json").write_text(json.dumps(row))


def write_held_order(land, row):
    """Write the work order record row to land/wo/<wo>.json."""
    (land / "wo").mkdir(parents=True, exist_ok=True)
    (land / "wo" / f"{row['wo']}.json").write_text(json.dumps(row))


@contextlib.contextmanager
def bounced_wait_boundary(now):
    """Fake the filesystem, a lane ledger reading "A · waits for B · -", git log's commit time (any other
    subprocess prints nothing) and v1._CWDS (reset to None) for stalled-wait patrol, with B's bounce an hour newer
    than its last commit. Yields the team stand-in t."""
    from codeteam2.team import v1

    t = SimpleNamespace(root=Path("/team"), lab=False, m={"land": {"enabled": True, "v55": False}},
                        lane_dir=lambda name: Path("/ledger"))
    bounce = Path("/team/land/wo/B.bounce.txt")
    ledger = Path("/ledger/.ledger.md")
    old = now - 5 * 3600

    def stat(path, **kwargs):
        if path == bounce:
            return SimpleNamespace(st_mtime=now - 4 * 3600)
        raise FileNotFoundError(path)

    def read(path, **kwargs):
        if path == ledger:
            return "A · waits for B · -\n"
        raise FileNotFoundError(path)

    def run(args, **kwargs):
        return SimpleNamespace(stdout=str(int(old)) if "log" in args else "")

    with patch.object(Path, "is_dir", lambda path: path in {Path("/team/land/wo"), Path("/trees/B")}), \
            patch.object(Path, "stat", stat), \
            patch.object(Path, "lstat", return_value=SimpleNamespace(st_mtime=old)), \
            patch.object(Path, "glob", return_value=[]), \
            patch.object(Path, "read_text", read), \
            patch.object(v1, "_CWDS", None), \
            patch("subprocess.run", side_effect=run):
        yield t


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


def squash_held_test_record(records, zone, cid, stamp):
    from urllib.parse import quote

    path = records / f"codeteam-squash-{quote('zone/' + zone, safe='')}"
    path.write_text(cid + "\n")
    os.utime(path, (stamp, stamp))
    return path


def squash_held_test_land_file(land, name, content):
    path = land / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)


def squash_held_test_no_send_back_line(zone, cid, stamp):
    import datetime as dt

    rendered = dt.datetime.fromtimestamp(stamp).astimezone().isoformat(timespec="seconds")
    return (f"{zone}: SQUASH HELD {cid}, out and not approved, untouched since {rendered}: "
            "waits on Kong's review (no approval or send-back recorded). Find out why; "
            "codeteam does not ask again.")


@pytest.fixture
def quiet_judge_transcript(tmp_path):
    folder = tmp_path / "session" / "subagents"
    folder.mkdir(parents=True)

    def write(tree, state, resumed=False):
        stamp = "1970-01-12T11:46:40+00:00"
        prompt = {"type": "user", "timestamp": stamp,
                  "message": {"content": f"Work in {tmp_path / 'old' if resumed else tree}"}}
        tail = {
            "retry wait": {"type": "api-request", "timestamp": stamp},
            "quiet": prompt,
            "dead": {"type": "user", "timestamp": stamp,
                     "message": {"content": "[Request interrupted by user]"}},
            "blocked": {"type": "assistant", "timestamp": stamp, "message": {"content": [
                {"type": "tool_use", "id": "tool1", "name": "Bash", "input": {"command": "build"}}]}},
            "handed back": {"type": "assistant", "timestamp": stamp,
                            "message": {"content": [{"type": "text", "text": "done"}]}},
        }[state]
        rows = [prompt]
        if resumed:
            rows.append({"type": "attachment", "timestamp": stamp, "attachment": {"type": "queued_command",
                         "prompt": f'<agent-message from="sender">\nWork now in {tree}'}})
        rows.append(tail)
        (folder / "agent-lead42.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))
        (folder / "agent-lead42.meta.json").write_text(json.dumps({"description": "repair"}))
        return {"transcript": str(tmp_path / "session.jsonl"), "state_since": 998200}

    return write


@pytest.fixture
def stalled_staged_case(tmp_path, request):
    stage, ids, tree_name = request.param
    root = tmp_path / "team"
    tree = root / "wo" / "alpha" / tree_name
    tree.parent.mkdir(parents=True)
    lane_dir = root / "workcrews" / "alpha"
    lane_dir.mkdir(parents=True)
    (lane_dir / ".ledger.md").write_text(f"repair · {stage} · {ids}\n")
    land_dir = root / "land"
    land_dir.mkdir()
    team = SimpleNamespace(root=root, m={"land": {"enabled": True, "v55": False}},
                           lane_dir=lambda name: root / "workcrews" / name, repo=tmp_path / "repo")
    now = 1_800_000_000
    date = f"@{now - 120 * 60}"
    with isolated_git(tree):
        env = dict(os.environ, GIT_AUTHOR_DATE=date, GIT_COMMITTER_DATE=date)
        subprocess.run(["git", "-C", str(tree), "commit", "-q", "--allow-empty", "-m", "base"],
                       env=env, check=True)
        base = subprocess.run(["git", "-C", str(tree), "rev-parse", "HEAD"],
                              capture_output=True, text=True, check=True).stdout.strip()
        subprocess.run(["git", "-C", str(tree), "commit", "-q", "--allow-empty", "-m", "work"],
                       env=env, check=True)
        yield SimpleNamespace(team=team, land_dir=land_dir, now=now,
                              record={"tree": str(tree), "zone": "alpha", "wo": "repair", "base": base})


@pytest.fixture
def staged_wait_case(tmp_path, request, monkeypatch):
    from codeteam2.team import v1

    zone, wo, ledgers = request.param
    root = tmp_path / "team"
    tree = root / "wo" / zone / wo
    tree.parent.mkdir(parents=True)
    (root / "land" / "wo").mkdir(parents=True)
    for lane, text in ledgers.items():
        directory = root / "workcrews" / lane
        directory.mkdir(parents=True)
        (directory / ".ledger.md").write_text(text)
    team = SimpleNamespace(root=root, m={"land": {"enabled": True, "v55": False}},
                           lane_dir=lambda name: root / "workcrews" / name, repo=tmp_path / "repo")
    now = 1_800_000_000
    old = now - 12 * 3600
    monkeypatch.setattr(v1, "_CWDS", None)
    with isolated_git(tree):
        env = dict(os.environ, GIT_AUTHOR_DATE=f"@{old}", GIT_COMMITTER_DATE=f"@{old}")
        subprocess.run(["git", "-C", str(tree), "commit", "-q", "--allow-empty", "-m", "work"],
                       env=env, check=True)
        os.utime(tree / ".git", (old, old))
        yield SimpleNamespace(team=team, lanes={lane: {} for lane in ledgers}, now=now,
                              record={"tree": str(tree), "zone": zone, "wo": wo})


@pytest.fixture
def patrol_case(tmp_path, monkeypatch):
    """A demo team builder, a task-file writer, a real message store and the current time, under a tmp HOME."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    now = time.time()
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
        team = Team(manifest)
        team.t.team_file.write_text(json.dumps({"product": "demo", "lanes": {"core": {"path": "."}}}))
        return team

    def task(list_name, ident, subject, status, age=0):
        folder = tmp_path / ".claude" / "tasks" / list_name
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{ident}.json"
        path.write_text(json.dumps({"id": ident, "subject": subject, "description": "", "status": status,
                                    "blocks": [], "blockedBy": []}))
        os.utime(path, (now - age, now - age))
        return path

    with real_store() as store:
        yield build, task, store, now


@pytest.fixture
def lists_case(tmp_path, monkeypatch):
    """A builder that writes a fixture team manifest and its task lists under a tmp HOME and returns the manifest."""
    monkeypatch.setenv("HOME", str(tmp_path))

    def build(settings, tasks):
        manifest = tmp_path / "team.toml"
        manifest.write_text(
            'product = "fixture"\n'
            f'repo = {json.dumps(str(tmp_path / "repo"))}\n'
            f'worktree_root = {json.dumps(str(tmp_path))}\n'
            'repo_name = "fixture"\nbase = "main"\n'
            '[[lanes]]\nname = "alpha"\npath = "."\n'
            '[[assistants]]\nname = "designer"\nrole = "designer"\ntier = "design"\n'
            f'[v2]\n{settings}'
        )
        team = Team(manifest)
        team.t.team_file.write_text(json.dumps({"lanes": {"alpha": {"path": "."}}}))
        for list_name, task_id, subject, status, age_h in tasks:
            folder = tmp_path / ".claude" / "tasks" / list_name
            folder.mkdir(parents=True, exist_ok=True)
            (folder / ".lock").touch()
            (folder / ".highwatermark").write_text(task_id)
            task = folder / f"{task_id}.json"
            task.write_text(json.dumps({"id": task_id, "subject": subject, "description": "",
                                        "activeForm": "working", "status": status,
                                        "blocks": [], "blockedBy": []}))
            timestamp = time.time() - age_h * 3600
            os.utime(task, (timestamp, timestamp))
        return manifest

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
