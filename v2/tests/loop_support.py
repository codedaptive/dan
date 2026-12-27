"""Shared loop, screen, team and deck test inputs."""
import json
from pathlib import Path
from types import SimpleNamespace

from dan.fakes.hc_core import FakeHcCore
from dan.fakes.terminals import FakeTerminals
from dan.model.errors import TerminalError
from dan.testing.stagger import Clock as Clock
from dan.testing import scheduler as loop
from dan.testing.scheduler import FakeStore
from dan.testing.scheduler_panes import FakeHerdr, owned as owned, seed_owned as seed_owned
from dan.testing.scheduler_team import FakeTeam

from dan.scheduler.plan import plan  # noqa: E402
from dan.team.team import Team
from dan.testing.team import team_inputs as make_inputs


INSTALL_YES = {
    "exists": True,
    "harness": {"claude_code": True},
    "branches": {"develop": "develop", "candidate": "candidate", "main": "main"},
    "mirror_remote": "origin",
}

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
    def __init__(self, d, keys):
        FakeTeam.__init__(self, d, keys)
        _, self.settings, self.ports = make_inputs(self.dir)
        self.ports.seats.inbox = self.t.inbox
        self.team_json = self.ports.seats.team_json
        self.home = self.dir
        self.data = self.ports.seats.data

    sessions = FakeTeam.sessions
    session = FakeTeam.session
    managed = FakeTeam.managed
    held = FakeTeam.held
    write_launch_script = FakeTeam.write_launch_script
    launch_refusal = FakeTeam.launch_refusal
    cap = 16

    def keep_awake(self):
        return set()

class KilledStartSetup:
    def setUp(self):
        self.team = DiskTeam(loop.root, ["a", "b"])
        self.team.render_roles = lambda: None
        self.team.approve_dirs = lambda warn=None: 0
        self.team.halted = lambda: False
        for s in self.team.sessions():
            s.kind = "staff"
        self.herdr = FakeHerdr({"a": "absent", "b": "absent"})
        self.store = FakeStore()
        self.logs = []
        self.rt = make_runtime(self.team, log=self.logs.append, herdr=self.herdr, store=self.store)
        self.rt.workspace = lambda create=True: "w1"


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


def loop_screen():
    from dan.screen import reader as screen
    from dan.screen.permission_prompt import QUESTION

    return SimpleNamespace(screen=screen, question=QUESTION)


def seat_run(address):
    return {"address": address, "started_at": 1.0, "previous_address": None, "reason": "mail", "parent": "",
            "ended_at": None, "exit_code": None}


def starts_turns(terminals):
    """The (address, text) pairs that reach the terminals from now on; each one puts its seat to work."""
    sent = []

    def on_input(address, text):
        sent.append((address, text))
        terminals.report(address, "working")

    terminals._input = on_input
    return sent


def docs_review_steps(tmp_path, monkeypatch, case, land):
    """The docs review scenario's steps and its first context, with its runtime (rt) and terminal input (sent)."""
    from dan.testing.docs_review import docs_review_scenario
    runtimes = []

    def build(*args, **kwargs):
        runtimes.append(make_runtime(*args, **kwargs))
        return runtimes[-1]

    steps = docs_review_scenario(tmp_path, monkeypatch, build, SCREEN_EMPTY)(case, land)
    ctx = next(steps)
    ctx.rt, = runtimes
    ctx.sent = starts_turns(ctx.rt.terminals)
    return steps, ctx


class AllTerminals(FakeTerminals):
    def __init__(self):
        super().__init__()
        self.operations = []

    def list(self, labels=None, machine=None):
        prefix = self._scope(machine)
        return [t for t in self._terms.values() if t.address.startswith(prefix)
                and (labels or {}).items() <= t.labels.items()]

    def kill(self, terminal, machine=None):
        self.operations.append(("kill", terminal))
        return super().kill(terminal, machine)

    def rm(self, terminal, machine=None):
        self.operations.append(("rm", terminal))
        return super().rm(terminal, machine)


class CoreTerminals(AllTerminals):
    def __init__(self):
        super().__init__()
        self.running = True
        self.streams = []
        self.hc_core = _CoreHc(self)

    def version(self):
        if not self.running:
            raise TerminalError("core_unreachable", "core stopped")
        return super().version()

    def events(self, labels=None, machine=None, idle=None):
        stream = super().events(labels, machine, idle)
        self.streams.append(stream)
        return stream

    def stop(self):
        self.running = False
        for stream in self.streams:
            stream.ended = True
        self._terms.clear()
        self._screens.clear()
        self._streams.clear()

    def start(self):
        self.running = True


class _CoreHc(FakeHcCore):
    def __init__(self, terminals):
        super().__init__()
        self.terminals = terminals

    def stop(self, session):
        super().stop(session)
        self.terminals.stop()

    def ensure(self, session):
        started = super().ensure(session)
        self.terminals.start()
        return started


def make_runtime(team, log=print, herdr=None, store=None, transport=None, clock=None, terminals=None, hc_core=None):
    from dataclasses import replace
    from dan.fakes.hc_core import FakeHcCore
    from dan.fakes.panes import FakePanes
    from dan.fakes.terminals import FakeTerminals
    from dan.scheduler.runtime import Runtime
    from dan.program.mirror import SWEEP_BRANCHES
    from dan.scheduler.team_seat_record import TeamSeatRecord
    from dan.seat.terminals_transport import TerminalsTransport
    from dan.fakes.net import FakeNet

    panes = herdr or FakePanes(clock or loop.clock)
    terminals = terminals or FakeTerminals()
    ports = loop.scheduler_ports(
        open_terminals=lambda _env: terminals,
        panes=panes, store=store or FakeStore(),
        transport=transport or TerminalsTransport(terminals, TeamSeatRecord(team)),
        readings=loop_screen(), docs_queue=lambda: SimpleNamespace(docs_next=lambda _: None, docs_review_on=lambda _: False),
        disk_free_gib=lambda _: 100.0, net=FakeNet(clock or loop.clock),
        open_team=lambda _: team, model_turns=lambda: loop.model_turns,
        resume_turn=lambda: loop.root / "resume-turn.json", context=loop.context.get, child_env=dict, sweep_script=SWEEP_BRANCHES)
    if clock is not None:
        ports = replace(ports, clock=clock)
    if isinstance(getattr(team, "dir", None), Path):
        ports.files.ensure_folder(team.dir)
    return Runtime(team, ports, log, hc_core=FakeHcCore() if hc_core is None else hc_core)


def deck_inputs():
    """Fixture trees use the program readers with process, volume and clock inputs under test control."""
    from dataclasses import replace
    from codeteam2.deck_ports import deck_ports
    from dan.fakes.panes import FakePanes
    return replace(deck_ports(), disk_free_gib=volume_reading, proc=loop.machine.proc, clock=loop.clock,
                   open_panes=lambda session: FakePanes(loop.clock))


def volume_reading(path):
    return 100.0
