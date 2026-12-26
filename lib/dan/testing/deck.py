"""Shared deck snapshots, screen expectations and in-memory inputs."""
import datetime as dt
from contextlib import nullcontext
from dataclasses import replace
from unittest.mock import Mock

from dan.fakes.mailstore import FakeMailStore

from dan.fakes.panes import FakePanes
from dan.ports.deck import DeckPorts
from dan.testing import scheduler as loop


def fake_deck(**overrides):
    panes = FakePanes(loop.clock)
    values = dict(files=loop.files, clock=loop.clock, proc=loop.machine.proc, environ={}, home=loop.files.home,
                  cwd=loop.root / "cwd",
                  open_panes=lambda name: panes, read_mail=Mock(), manifest=Mock(), open_team=Mock(),
                  disk_free_gib=lambda path: 100.0)
    return DeckPorts(**(values | overrides))


def mailbox(path, ports=None):
    """A fake mailbox with a file identity for the collector's change detector."""
    ports = ports or fake_deck()
    store = FakeMailStore(ports.clock)
    ports.files.ensure_folder(path.parent)
    ports.files.write_atomic(path, b"")
    return store, replace(ports, read_mail=lambda name: nullcontext(store))


def ReadOnlyHerdr(agents, panes):
    """Seed independent listings, including agents whose panes are gone."""
    client = FakePanes(loop.clock)
    client._agents = dict(enumerate(agents))
    client._panes = dict(enumerate(panes))
    return client


# 15:00 local on 2026-11-02. "Today" in the messages fixture starts at local midnight.
NOW = dt.datetime(2026, 11, 2, 15, 0).astimezone().timestamp()
MIN = 60
HOUR = 3600


RUNNER_KEYS = {"state", "pid", "beat_age_s", "budget", "used", "load", "load_max", "swap", "swap_max", "load_hold",
               "swap_hold"}


def iso(ts):
    return dt.datetime.fromtimestamp(ts).astimezone().isoformat(timespec="seconds")


def seed_messages(store):
    """Mail around NOW, in creation order (= id order = time order): one from yesterday, a held and a queued
    message, two delivered today (one a broadcast to ALL, one with a long body), and a runtime command that
    no count may include."""
    from dan.model.mail import RUNTIME

    def put(ts, sender, recipient, target, state="delivered", delivered=None, body="a note"):
        mid = store.add("general", sender, "REQUEST", recipient, target, body)
        store.rows[mid].update(ts=iso(ts), state=state, delivered_at=iso(delivered) if delivered else None)
        return mid

    ids = {
        "old": put(NOW - 29 * HOUR, "Old", "Coord-a", "a", delivered=NOW - 29 * HOUR),
        "held": put(NOW - 150 * MIN, "Orc", "Coord-b", "b", state="held"),
        "queued": put(NOW - 110 * MIN, "Orc", "Coord-a", "a", state="queued"),
        "direct": put(NOW - 45 * MIN, "Coord-a", "Orc", "orc", delivered=NOW - 44 * MIN,
                      body="line one\n\n   line   two " + "x" * 200),
        "broadcast": put(NOW - 30 * MIN, "Kong", "ALL", "orc", delivered=NOW - 29 * MIN),
    }
    ids["runtime"] = store.add("runtime", "codeteam", RUNTIME, "Coord-a", "a", "/compact")
    store.rows[ids["runtime"]].update(ts=iso(NOW - 5 * MIN), state="queued")
    return ids


def job(ticket, cls="full", state="queued", **fields):
    """A job file's contents: the runner's JSON fields, times in epoch seconds."""
    return {"ticket": ticket, "class": cls, "state": state, **fields}


def queue_class(queue, name):
    """The class row named name in a queue dict."""
    return next(c for c in queue["classes"] if c["class"] == name)


def render_session(team, key, name, role, status="working", since=NOW - 600, flags=None, held=0, agents=(),
                   **fields):
    """A session as collect and model give it. `fields` replace whole top-level keys."""
    base = {"between_turns": False, "blocked": False, "blocked_for_s": None, "held": False, "typing": False,
            "permission_prompt": False, "permission_prompt_for_s": None,
            "api_error": False, "waiting_on_finished_child": False}
    return {"team": team, "key": key, "name": name, "role": role, "agent": f"{team}-{key}",
            "cwd": f"/t/{team}/{key}", "sid": f"sid-{key}", "model": "claude-opus-5-5", "effort": "high",
            "herdr": {"status": status, "since": since}, "transcript_state": "in-turn",
            "transcript_mtime": NOW - 30,
            "context": {"used_pct": 42.0, "window": 1000000, "compactions": 2, "compactions_partial": False},
            "cache": {"warm": True, "expires_in_s": 1200, "hit_ratio": 0.9},
            "cost": {"session_usd": 3.2, "seat_today_usd": 10.1, "seat_today_partial": False},
            "mail": {"waiting": held, "held": held, "delivered_today": 4,
                     "oldest_waiting_s": 300 if held else None},
            "draft_since": None, "prompt_first_seen": None, "prompt_since": None, "api_error": None, "idle_exit_in_s": None,
            "recent": {"tools": [{"name": "Bash", "summary": "pytest -q"}], "messages": []},
            "agents": list(agents), "flags": {**base, **(flags or {})}, **fields}


def render_agent(agent_id="a1", **fields):
    return {"id": agent_id, "type": "coder",
            "description": "port the parser to the new store API, then fix the three failing tests in the lane",
            "depth": 2, "parent": None, "finished": False, "worktree": "/t/alpha/wt", "started": NOW - 900,
            "last_write": NOW - 40, "last_state": "in-turn", "tokens": 12345,
            "flags": {"stalled": False, "waiting_on_finished_child": False, "orphan": False,
                      "superseded_by": None}, **fields}


def render_messages():
    """alpha's messages: two in the log, one from a session of the team (Orc-Alpha, an orc) and one from a sender
    that is not a session of the team."""
    return {"hourly": [i % 5 for i in range(24)], "last_hour": 7,
            "top_senders": [["Orc-Alpha", 5], ["Coord-a", 3]], "top_recipients": [["Coord-a", 4]],
            "broadcasts_today": 1, "queued": 2, "held": 2, "delivered_today": 9,
            "last": [{"id": 9, "ts": NOW - 60, "sender": "Orc-Alpha", "kind": "REQUEST", "recipient": "Coord-a",
                      "text": "check the dialog on the screen now"},
                     {"id": 8, "ts": NOW - 120, "sender": "Stranger", "kind": "NOTE", "recipient": "all",
                      "text": "a broadcast"}],
            "by_target": {"a": {"waiting": 2, "held": 2, "delivered_today": 4, "oldest_waiting_ts": iso(NOW - 600)}},
            "max_id": 40}


def render_job(ticket, cls, state, **fields):
    """A job as read_queue gives it: the whitelisted fields, times in epoch seconds, kind run and no position or hold
    unless the fields say so. A queued job carries position and waiting_s, a running one running_s and pid_alive; the
    panel reads those, not the file."""
    return {"ticket": ticket, "class": cls, "state": state, "kind": "run", "team": "alpha", "session": "Coord-b",
            "worktree": f"/t/alpha/{ticket}", "submitted": NOW - 900, "started": None, "finished": None, "pid": None,
            "cost": None, "estimated_start": None, "position": None, "hold": None, **fields}


def render_class(name, ceiling, running=(), queued=(), n=0, median_s=None, max_s=None, broken=0, guaranteed=1,
                 window_h=24):
    """A class as read_queue gives it. held counts the queued jobs by their hold, as read_queue does."""
    held = {hold: sum(1 for job in queued if job["hold"] == hold) for hold in ("warm", "load", "swap")}
    return {"class": name, "guaranteed": guaranteed, "ceiling": ceiling, "running": list(running),
            "queued": list(queued), "waits": {"n": n, "median_s": median_s, "max_s": max_s, "window_h": window_h},
            "broken": broken, "held": held}


def render_runner(**fields):
    """A runner as read_runner gives it: live, with the budget in use, load and swap and the holds the runner reports.
    The box prints no load reading and shows a last-beat age for a stale runner."""
    return {"state": "live", "pid": 111, "beat_age_s": 5, "budget": 6, "used": 3.0, "load": 12.34, "load_max": 36,
            "swap": 0.5, "swap_max": 0.9, "load_hold": True, "swap_hold": True, **fields}


def render_queue():
    """A queue in read_queue's shape, with a live runner. full runs a job and has three waits in 24 h; post is
    idle; pre has a broken job and no waits; dev has a ceiling of 0 and runs a slot job (pid gone) and a run whose cost
    is not known. It queues three: a slot held for the warm, one with no estimated start, one with no position. One
    unreadable file."""
    running_full = render_job("f-run", "full", "running", kind="run", team="alpha", session="Coord-a",
                              started=NOW - 600, pid=4242, cost=4.0, running_s=600, pid_alive=True)
    running_slot = render_job("d-run", "dev", "running", kind="slot", started=NOW - 60, pid=9999, cost=1.0,
                              running_s=60, pid_alive=False)
    running_dev = render_job("d-run2", "dev", "running", session="Coord-c", started=NOW - 300, pid=5555,
                             running_s=300, pid_alive=True)
    queued_1 = render_job("d-q1", "dev", "queued", kind="slot", submitted=NOW - 200, estimated_start=NOW + 1800,
                          position=1, waiting_s=200, hold="warm")
    queued_2 = render_job("d-q2", "dev", "queued", session="Orc-Alpha", submitted=NOW - 100, position=2, waiting_s=100)
    queued_3 = render_job("d-q3", "dev", "queued", session="Coord-c", submitted=NOW - 50, waiting_s=50)
    return {"unknown": 1, "runner": render_runner(),
            "classes": [render_class("full", 1, [running_full], n=3, median_s=120.0, max_s=600.0),
                        render_class("post", 2),
                        render_class("pre", 2, broken=1),
                        render_class("dev", 0, [running_slot, running_dev], [queued_1, queued_2, queued_3])]}


def two_queue_builds():
    queues = []
    for label, running, queued in (("codeteam", "alpha-run", "alpha-wait"),
                                   ("codeteam-jj", "beta-run", "beta-wait")):
        run = render_job(running, "full", "running", session=running, running_s=60, pid_alive=True)
        wait = render_job(queued, "full", "queued", session=queued, position=1, waiting_s=30)
        queues.append({"label": label, "unknown": 0, "runner": render_runner(),
                       "classes": [render_class("full", 1, [run], [wait])]})
    return {"queues": queues, "warms": [], "procs": {}}


def row_text(row):
    return "".join(text for text, _ in row)


def has(colour, word):
    """A colour is None or space-separated words (a palette word and/or bold): membership, never equality."""
    return word in (colour or "").split()


def colour_at(row, col):
    """The colour of the segment under column `col`."""
    for text, colour in row:
        if col < len(text):
            return colour
        col -= len(text)
    raise AssertionError(f"column past the end of {row_text(row)!r}")


def colour_of(row, needle, start=0):
    """The colour under the first character of `needle`, searched from column `start`."""
    col = row_text(row).find(needle, start)
    if col < 0:
        raise AssertionError(f"{needle!r} not in {row_text(row)[start:]!r}")
    return colour_at(row, col)


def find_box(texts, title):
    """(row, left corner column, right corner column) of the first box whose top border carries `title`."""
    for y, line in enumerate(texts):
        at = line.find(title)
        while at >= 0:
            x0 = line.rfind("╭", 0, at)
            if x0 >= 0 and set(line[x0 + 1:at]) <= {"─", " "}:
                return y, x0, line.index("╮", at)
            at = line.find(title, at + 1)
    raise AssertionError(f"no box titled {title!r} in:\n" + "\n".join(texts))


def render_snapshot():
    """Three teams. alpha is up: Orc-Alpha (orc) between turns; Coord-a (lane) blocked 3m with held mail, context
    85% and two subagents; Coord-b (lane, Sonnet, max effort, cold cache) idle, typing, with an api error and an idle
    exit. beta is down with one session (Kong, guard) whose fields are unknown; its messages are None (a failed
    source). gamma is HALTED with no sessions and mail waiting. Two alerts."""
    alpha = {"name": "alpha", "manifest": "/m/alpha.toml", "home": "/t/alpha/team", "root": "/t/alpha",
             "state": "up", "heartbeat_age_s": 5, "cap": 2, "running": 3, "lanes_running": 1, "mail_waiting": 2,
             "msgs_last_hour": 7, "messages": render_messages(),
             "sessions": [
                 render_session("alpha", "orc", "Orc-Alpha", "orc", flags={"between_turns": True},
                                recent={"tools": [{"name": "Read", "summary": "render.py"}],
                                        "messages": [{"dir": "out", "ts": NOW - 120, "peer": "Coord-a",
                                                      "kind": "REQUEST", "text": "look again"}]}),
                 render_session("alpha", "a", "Coord-a", "lane", status="blocked", since=NOW - 400, held=2,
                                flags={"blocked": True, "blocked_for_s": 180, "held": True},
                                agents=[render_agent(),
                                        render_agent("a2", type="tester", description="baseline tests", depth=1,
                                                     finished=True, started=NOW - 1200, last_write=NOW - 1000,
                                                     tokens=500)],
                                context={"used_pct": 85.0, "window": 1000000, "compactions": 2,
                                         "compactions_partial": False}),
                 render_session("alpha", "b", "Coord-b", "lane", status="idle", since=NOW - 60,
                                flags={"typing": True, "api_error": True},
                                model="claude-sonnet-4-6", effort="max",
                                cache={"warm": False, "expires_in_s": None, "hit_ratio": None},
                                cost={"session_usd": 3.2, "seat_today_usd": 10.1, "seat_today_partial": True},
                                context={"used_pct": 60.0, "window": 1000000, "compactions": 2,
                                         "compactions_partial": True},
                                draft_since=NOW - 20, api_error="overloaded", idle_exit_in_s=18000,
                                recent={"tools": [], "messages": []})]}
    beta = {"name": "beta", "manifest": "/m/beta.toml", "home": "/t/beta/team", "root": "/t/beta", "state": "down",
            "heartbeat_age_s": None, "cap": None, "running": 0, "lanes_running": 0, "mail_waiting": None,
            "msgs_last_hour": None, "messages": None,
            "sessions": [render_session("beta", "kong", "Kong", "guard", status="?", since=None, model=None,
                                        effort=None, context=None,
                                        cost={"session_usd": None, "seat_today_usd": None,
                                              "seat_today_partial": False})]}
    gamma = {"name": "gamma", "manifest": "/m/gamma.toml", "home": "/t/gamma/team", "root": "/t/gamma",
             "state": "HALTED", "heartbeat_age_s": 8040, "cap": 3, "running": 0, "lanes_running": 0,
             "mail_waiting": 3, "msgs_last_hour": 0, "messages": None, "sessions": []}
    builds = {"queues": [{"label": "codeteam", **render_queue()}],
              "warms": [{"state": "held", "worktree": "/t/alpha/wt2", "elapsed_s": 100}], "procs": {}}
    alerts = [{"key": "over_cap:alpha:cap", "kind": "over_cap", "team": "alpha", "session": None,
               "text": "alpha has 3 lanes awake over its cap of 2", "since": NOW - 60},
              {"key": "blocked:alpha:Coord-a", "kind": "blocked", "team": "alpha", "session": "Coord-a",
               "text": "Coord-a blocked 3m00s",
               "since": NOW - 180}]
    return {"version": 1, "at": NOW, "took_s": 0.1, "errors": [], "volume": {"free_gb": 300.0},
            "teams": [alpha, beta, gamma], "builds": builds, "alerts": alerts}


# The space budget's worst case (plan, Rework 2): names at their caps, 3-digit counts, `23h59m` durations.
STRESS_TEAM, STRESS_TEAM2 = "stress-team-name", "second-team-long"
STRESS_HALTED, STRESS_DOWN = "halted-team-name", "down-team-name-x"
DAY_S = 86340


STRESS_HOLDS = ("warm", "load", "swap", None)


def stress_name(n, kind="Lane"):
    return f"{kind}{n:02d}-session-names"


def stress_session(n):
    name, mail = stress_name(n), {"waiting": 0, "held": 0, "delivered_today": 123, "oldest_waiting_s": None}
    fields = {"since": NOW - DAY_S, "cost": {"session_usd": 123.45, "seat_today_usd": 123.45,
                                             "seat_today_partial": True},
              "context": {"used_pct": 100.0, "window": 1000000, "compactions": 123, "compactions_partial": True}}
    if n == 1:
        flags = {"waiting_on_finished_child": True, "blocked": True, "blocked_for_s": DAY_S, "held": True,
                 "permission_prompt": True, "permission_prompt_for_s": DAY_S, "typing": True, "api_error": True}
        mail = {"waiting": 123, "held": 123, "delivered_today": 123, "oldest_waiting_s": DAY_S}
        tools = [{"name": f"Tool{i}", "summary": f"summary of the tool call number {i}"} for i in range(5)]
        msgs = [{"dir": "in" if i % 2 else "out", "ts": NOW - 60 * i, "peer": stress_name(2), "kind": "REQUEST",
                 "text": f"message number {i} of the detail"} for i in range(5)]
        fields.update(status="blocked", role="designer", effort="xhigh", draft_since=NOW - 20,
                      prompt_since=NOW - DAY_S, api_error="overloaded", idle_exit_in_s=DAY_S,
                      recent={"tools": tools, "messages": msgs})
    elif n == 2:
        flags = {"blocked": True, "blocked_for_s": DAY_S}
        fields["status"] = "blocked"
    elif n == 3:
        flags = {"held": True}
        mail = {"waiting": 123, "held": 123, "delivered_today": 123, "oldest_waiting_s": DAY_S}
    elif n == 4:
        flags = {"typing": True}
        fields["draft_since"] = NOW - 20
    elif n == 5:
        flags = {"api_error": True}
        fields.update(status="idle", api_error="overloaded")
    elif n == 6:
        flags = {}
        mail = {"waiting": 123, "held": 0, "delivered_today": 123, "oldest_waiting_s": DAY_S}
    elif n == 7:
        flags = {}
        fields.update(status="idle", idle_exit_in_s=DAY_S)
    else:
        flags = {"permission_prompt": True, "permission_prompt_for_s": DAY_S}
        fields.update(status="working", prompt_since=NOW - DAY_S)
    role = fields.pop("role", "lane")
    return render_session(STRESS_TEAM, f"s{n}", name, role, flags=flags, mail=mail, **fields)


def stress_snapshot():
    """The worst case the screen must survive: stress-team-name (up, loop 23h59m) with eight sessions, one per badge
    (Lane01 has every flag, held mail, and 5 tools and 5 messages of detail), second-team-long (up) with 20 sessions
    to scroll, two teams not up with 3-digit mail; a running job whose pid is gone,
    12 queued jobs at 2-digit positions with holds, waits of 123 at 23h59m; 123 alerts and 123 source errors."""
    messages = {"hourly": [i % 7 for i in range(24)], "last_hour": 123,
                "top_senders": [[stress_name(i), 123] for i in range(1, 6)],
                "top_recipients": [[stress_name(i), 123] for i in range(1, 6)],
                "broadcasts_today": 123, "queued": 123, "held": 123, "delivered_today": 123, "max_id": 999,
                "last": [{"id": 900 + i, "ts": NOW - 60 * i, "sender": stress_name(i % 7 + 1),
                          "kind": "REQUEST", "recipient": stress_name((i + 1) % 7 + 1),
                          "text": "a message long enough to need cutting in any box of the deck"} for i in range(10)],
                "by_target": {}}
    worktree = "/t/stress/worktree-with-a-very-long-name"
    stress = {"name": STRESS_TEAM, "manifest": "/m/s.toml", "home": "/t/stress/team", "root": "/t/stress",
              "state": "up", "heartbeat_age_s": DAY_S, "cap": 123, "running": 8, "lanes_running": 12,
              "mail_waiting": 123, "msgs_last_hour": 123, "messages": messages,
              "sessions": [stress_session(n) for n in range(1, 9)]}
    second = {"name": STRESS_TEAM2, "manifest": "/m/s2.toml", "home": "/t/second/team", "root": "/t/second",
              "state": "up", "heartbeat_age_s": 5, "cap": 4, "running": 20, "lanes_running": 2, "mail_waiting": 0,
              "msgs_last_hour": 3, "messages": render_messages(),
              "sessions": [render_session(STRESS_TEAM2, f"c{n}", stress_name(n, "Crew"), "lane")
                           for n in range(1, 21)]}
    halted = {"name": STRESS_HALTED, "manifest": "/m/h.toml", "home": "/t/h/team", "root": "/t/h",
              "state": "HALTED", "heartbeat_age_s": DAY_S, "cap": 3, "running": 0, "lanes_running": 0,
              "mail_waiting": 123, "msgs_last_hour": 0, "messages": None, "sessions": []}
    down = {"name": STRESS_DOWN, "manifest": "/m/d.toml", "home": "/t/d/team", "root": "/t/d", "state": "down",
            "heartbeat_age_s": None, "cap": None, "running": 0, "lanes_running": 0, "mail_waiting": 456,
            "msgs_last_hour": None, "messages": None, "sessions": []}
    gone = render_job("r-gone", "full", "running", kind="slot", team=STRESS_TEAM, session=stress_name(1),
                      worktree=worktree, started=NOW - DAY_S, pid=4242, cost=123.4, running_s=DAY_S,
                      pid_alive=False)
    alive = render_job("r-alive", "dev", "running", team=STRESS_TEAM, session=stress_name(2), worktree=worktree,
                       started=NOW - 600, pid=5555, cost=12.3, running_s=600, pid_alive=True)
    queued = [render_job(f"q{n}", "dev", "queued", team=STRESS_TEAM, session=stress_name(n % 7 + 1),
                         worktree=worktree, estimated_start=NOW + 1800, position=n, waiting_s=DAY_S,
                         hold=STRESS_HOLDS[n % 4]) for n in range(10, 22)]
    queue = {"unknown": 123, "runner": render_runner(),
             "classes": [render_class("full", 1, [gone], n=123, median_s=DAY_S, max_s=DAY_S),
                         render_class("post", 2), render_class("pre", 2, broken=123),
                         render_class("dev", 0, [alive], queued)]}
    builds = {"queues": [{"label": "codeteam", **queue}], "warms": [{"state": "held", "worktree": worktree, "elapsed_s": DAY_S}],
              "procs": {}}
    alerts = [{"key": f"held:{STRESS_TEAM}:{n}", "kind": "held", "team": STRESS_TEAM, "session": stress_name(3),
               "text": f"held mail number {n} for a session with a long name", "since": NOW - n} for n in range(123)]
    return {"version": 1, "at": NOW, "took_s": 0.1, "errors": [f"source {n} failed" for n in range(123)],
            "volume": {"free_gb": 300.0}, "teams": [stress, second, halted, down], "builds": builds,
            "alerts": alerts}


def fleet_snapshot():
    """8 up teams, 60 sessions (7 or 8 each), every session working with a running subagent, and two more running
    jobs in every build class on top of render_queue's: the most motion the deck can show."""
    teams = []
    for n in range(8):
        name = f"team-{n}"
        sessions = [render_session(name, f"s{k}", f"Lane-{n}-{k}", "lane", status="working",
                                   agents=[render_agent(f"a{n}{k}")]) for k in range(8 if n < 4 else 7)]
        teams.append({"name": name, "manifest": f"/m/{name}.toml", "home": f"/t/{name}/team", "root": f"/t/{name}",
                      "state": "up", "heartbeat_age_s": 5, "cap": 4, "running": len(sessions), "lanes_running": 2,
                      "mail_waiting": 0, "msgs_last_hour": 7, "messages": render_messages(),
                      "sessions": sessions})
    queue = render_queue()
    for cls in ("full", "post", "pre", "dev"):
        queue_class(queue, cls)["running"] += [
            render_job(f"{cls}-r{i}", cls, "running", team=f"team-{i}", session=f"Lane-{i}-0", started=NOW - 60,
                       pid=7000 + i, cost=1.0, running_s=60, pid_alive=True) for i in range(2)]
    builds = {"queues": [{"label": "codeteam", **queue}], "warms": [], "procs": {}}
    return {"version": 1, "at": NOW, "took_s": 0.1, "errors": [], "volume": {"free_gb": 300.0}, "teams": teams,
            "builds": builds, "alerts": []}


def a_session(snap, name):
    return next(s for t in snap["teams"] for s in t["sessions"] if s["name"] == name)


def a_team(snap, name):
    return next(t for t in snap["teams"] if t["name"] == name)


# Fixture tweaks for screen cases: each returns a function that changes a snapshot in place.
def set_team(name, **fields):
    return lambda snap: a_team(snap, name).update(fields)


def set_session(name, **fields):
    return lambda snap: a_session(snap, name).update(fields)


def set_flags(name, **fields):
    return lambda snap: a_session(snap, name)["flags"].update(fields)


def set_mail(name, **fields):
    return lambda snap: a_session(snap, name)["mail"].update(fields)


def set_volume(free_gb):
    return lambda snap: snap["volume"].update(free_gb=free_gb)


def chain(*tweaks):
    def tweak(snap):
        for one in tweaks:
            one(snap)
    return tweak


def case(name, box=None, line=None, *, snap=None, tweak=None, builds=None, empty=None, before=(), order=(), has=(),
         absent=(), lower=False, regex=None, not_regex=None, exact=None, colours=(), uncoloured=(), coloured=(),
         count=None, **view):
    """One row of a screen table, checked by RenderCase.check_case.

    The rows are render((snap or render_snapshot)() changed by tweak, width, **view), width 120 unless view names it;
    or, with builds, the BUILDS body rows _build_rows(builds, math.inf) gives. box narrows them to the box with that
    title. line picks one of them: an index, a substring or a compiled pattern that exactly one row holds; None
    takes the text of them all. The checks: empty (whether there are no rows at all), before (selectors whose rows come in that order),
    order (texts in that order), has, absent (on the lowered text with lower), regex, not_regex, exact (the whole
    text), colours ((needle, "word word"[, after]): the colour under needle, searched from after, carries each word),
    uncoloured ((needle, word): it does not), coloured (words some non-blank segment of the row carries), count
    ((needle, n): n rows hold needle)."""
    return {"name": name, "box": box, "line": line, "snap": snap, "tweak": tweak, "builds": builds, "empty": empty,
            "before": before, "order": order, "has": has, "absent": absent, "lower": lower, "regex": regex,
            "not_regex": not_regex, "exact": exact, "colours": colours, "uncoloured": uncoloured,
            "coloured": coloured, "count": count, "view": view}


def render_empty_queue():
    """read_queue's shape with nothing in it: no jobs, no waits, no broken jobs, no unreadable file, and no runner."""
    runner = {key: None for key in RUNNER_KEYS} | {"state": "none"}
    return {"unknown": 0, "runner": runner,
            "classes": [render_class(name, 1) for name in ("full", "post", "pre", "dev")]}


def hhmm(ts, secs=False):
    return dt.datetime.fromtimestamp(ts).astimezone().strftime("%H:%M:%S" if secs else "%H:%M")


def broken_boxes(texts):
    """Every box fault: a top corner with no right corner, a side row whose ends are not `│`, a box that never
    closes, or corners that do not pair up."""
    faults = []
    for y, line in enumerate(texts):
        for x0, char in enumerate(line):
            if char != "╭":
                continue
            x1 = line.find("╮", x0)
            if x1 < 0:
                faults.append(f"row {y}: no ╮ after column {x0}: {line!r}")
                continue
            for yy in range(y + 1, len(texts)):
                row = texts[yy].ljust(x1 + 1)
                if row[x0] == "╰" and row[x1] == "╯" and set(row[x0 + 1:x1]) == {"─"}:
                    break
                if row[x0] != "│" or row[x1] != "│":
                    faults.append(f"row {yy}: the box from row {y} needs │ at {x0} and {x1}: {texts[yy]!r}")
                    break
            else:
                faults.append(f"the box at row {y} column {x0} never closes")
    counts = {corner: sum(t.count(corner) for t in texts) for corner in "╭╮╰╯"}
    if len(set(counts.values())) > 1:
        faults.append(f"corners do not pair up: {counts}")
    return faults


def tall_snapshot():
    """render_snapshot plus delta, an up team with 30 sessions (Coord-d00..Coord-d29, the last visible ones), and 60
    more queued dev jobs: taller than any screen, so pinning has to scroll and the job strip has to be cut."""
    snap = render_snapshot()
    sessions = [render_session("delta", f"d{n:02d}", f"Coord-d{n:02d}", "lane") for n in range(30)]
    snap["teams"].append({"name": "delta", "manifest": "/m/delta.toml", "home": "/t/delta/team", "root": "/t/delta",
                          "state": "up", "heartbeat_age_s": 3, "cap": 4, "running": 30, "lanes_running": 2,
                          "mail_waiting": 0, "msgs_last_hour": 3, "messages": render_messages(),
                          "sessions": sessions})
    queue_class(snap["builds"]["queues"][0], "dev")["queued"] += [
        render_job(f"d-x{n}", "dev", "queued", position=n + 3, waiting_s=10) for n in range(60)]
    return snap


# The left column at 120 columns is width - 54; the right one starts after a one-column gap.
LEFT_120 = 66
KEY_LINE = "↑↓ j k move   ⏎ expand   a all agents   t team   q quit"
WARM = {"state": "held", "worktree": "/t/alpha/wt2", "elapsed_s": 100}
BUDGET_WIDTHS = (80, 120, 150, 180, 186, 240)


def box_bodies(texts, title):
    """The body text of each row of the box titled `title`, between `│ ` and ` │`, right spaces stripped."""
    y, x0, x1 = find_box(texts, title)
    out = []
    for text in texts[y + 1:]:
        if text[x0:x0 + 1] != "│":
            break
        out.append(text[x0 + 2:x1 - 1].rstrip())
    return out


def coral_box(rows):
    """The focus box (the one coral border) as (texts cut to the box, closed): its rows from the title down, and
    whether its bottom border is on screen. None when no coral top corner shows."""
    texts = [row_text(row) for row in rows]
    for y, (row, text) in enumerate(zip(rows, texts)):
        x0 = text.find("╭")
        while x0 >= 0 and not has(colour_at(row, x0), "coral"):
            x0 = text.find("╭", x0 + 1)
        if x0 < 0:
            continue
        x1 = text.index("╮", x0)
        box = [text[x0:x1 + 1]]
        for below in texts[y + 1:]:
            below = below.ljust(x1 + 1)
            box.append(below[x0:x1 + 1])
            if below[x0] == "╰" and below[x1] == "╯":
                return box, True
            if below[x0] != "│" or below[x1] != "│":
                break
        return box, False
    return None


def middle_rows(texts):
    """The screen rows between the pinned top (header, legend, blank, FLEET box) and the pinned bottom (ALERTS box
    and the key line)."""
    fleet = next((y for y, t in enumerate(texts) if t.startswith("╭─ FLEET")), None)
    if fleet is not None:
        start = next((y for y in range(fleet + 1, len(texts)) if texts[y].startswith("╰")), len(texts) - 1) + 1
    else:
        start = 0
        while start < len(texts) and ("CODETEAM DECK" in texts[start] or "■ orc" in texts[start]
                                      or not texts[start].strip()):
            start += 1
    end = len(texts) - (1 if texts and texts[-1].strip() == KEY_LINE else 0)
    end = next((y for y in range(start, end) if texts[y].startswith("╭─ ALERTS")), end)
    return texts[start:end]


def box_span(texts, title):
    """(top row, bottom row, left column, right column) of the first box titled `title`."""
    y, x0, x1 = find_box(texts, title)
    for bottom in range(y + 1, len(texts)):
        if texts[bottom][x0:x0 + 1] == "╰":
            return y, bottom, x0, x1
    raise AssertionError(f"the box {title!r} never closes:\n" + "\n".join(texts))


def quiet_messages():
    """A team's messages with nothing in the log: its box is the from and to rows."""
    return {"hourly": [0] * 24, "last_hour": 0, "top_senders": [], "top_recipients": [], "broadcasts_today": 0,
            "queued": 0, "held": 0, "delivered_today": 0, "last": [], "by_target": {}, "max_id": 0}


def plain_team(name, sessions):
    """An up team with `sessions` plain lane sessions: its box is 4 rows plus one per session."""
    return {"name": name, "manifest": f"/m/{name}.toml", "home": f"/t/{name}/team", "root": f"/t/{name}",
            "state": "up", "heartbeat_age_s": 5, "cap": 2, "running": sessions, "lanes_running": 0,
            "mail_waiting": 0, "msgs_last_hour": 0, "messages": quiet_messages(),
            "sessions": [render_session(name, f"k{n}", f"{name}-s{n}", "lane") for n in range(sessions)]}


def plain_snapshot(teams):
    return {"version": 1, "at": NOW, "took_s": 0.1, "errors": [], "volume": {"free_gb": 300.0}, "teams": teams,
            "builds": {"queues": [{"label": "codeteam", **render_empty_queue()}], "warms": [], "procs": {}},
            "alerts": []}


# Twelve tool names, far wider together than any focus box body.
LONG_TRACE = ["Read", "Grep", "Edit", "Bash", "Read", "MultiEdit", "Bash", "Write", "Read", "Edit", "Bash",
              "TodoWrite"]
TURNS = [100, 200, 400, 800, {"compacted": True}, 100, 300]
A3 = "alpha · 3 sessions"


# The motion tests' screen grid: each cell's character and colour words.
def words(colour):
    return frozenset((colour or "").split())


def grid(rows):
    """{(y, x): (character, colour words)} for every cell of the rows."""
    out = {}
    for y, row in enumerate(rows):
        x = 0
        for text, colour in row:
            for ch in text:
                out[(y, x)] = (ch, words(colour))
                x += 1
    return out


def tagged_span(cells):
    """The (y, x) cells covered by motion.cells' tagged segments."""
    return {(y, x + i) for y, x, text, _, _ in cells for i in range(len(text))}


def changed(a, b):
    return {pos for pos in a.keys() | b.keys() if a.get(pos) != b.get(pos)}
