"""The deck tests' shared setup (one file for every v2/tests deck test): the fixed clock, the fixture writers
(jsonl, manifests, messages, queue jobs, the build queue's files), the fixture snapshots and session rows render and
the page draw, the fake herdrs, the screen readers (rows, boxes, colours), the screen-table rows (case and its fixture
tweaks) RenderCase checks, the collect() fixtures and the readers' base cases, the transcript records, the motion
grid, landing collection scenarios and environment, the home-neutral team and HOME fixture, the task-lists team and its fake codeteam2.lists, and the page
helpers that run web/js under node. It holds no tests.
Kept as one file well past the 150- and 300-line limits: it is the one setup file the small-files rule gives the
deck tests' folder (work order Step 1.5).
"""
import datetime as dt
import importlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import contextmanager
from html.parser import HTMLParser
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock, patch

import pytest

from codeteam2.herdr import Herdr


# 15:00 local on 2026-11-02. "Today" in the messages fixture starts at local midnight.
NOW = dt.datetime(2026, 11, 2, 15, 0).astimezone().timestamp()
MIN = 60
HOUR = 3600


RUNNER_KEYS = {"state", "pid", "beat_age_s", "budget", "used", "load", "load_max", "swap", "swap_max", "load_hold",
               "swap_hold"}


def iso(ts):
    return dt.datetime.fromtimestamp(ts).astimezone().isoformat(timespec="seconds")


def write_jsonl(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))


def job(ticket, cls="full", state="queued", **fields):
    """A job file's contents: the runner's JSON fields, times in epoch seconds."""
    return {"ticket": ticket, "class": cls, "state": state, **fields}


def queue_class(queue, name):
    """The class row named name in a queue dict."""
    return next(c for c in queue["classes"] if c["class"] == name)


def seed_messages(store):
    """Mail around NOW, in creation order (= id order = time order): one from yesterday, a held and a queued
    message, two delivered today (one a broadcast to ALL, one with a long body), and a runtime command that
    no count may include."""
    from codeteam2.store import RUNTIME

    def put(ts, sender, recipient, target, state="delivered", delivered=None, body="a note"):
        mid = store.add("general", sender, "REQUEST", recipient, target, body)
        store.db.execute("UPDATE messages SET ts=?, state=?, delivered_at=? WHERE id=?",
                         (iso(ts), state, iso(delivered) if delivered else None, mid))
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
    store.db.execute("UPDATE messages SET ts=?, state='queued' WHERE id=?", (iso(NOW - 5 * MIN), ids["runtime"]))
    return ids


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


class RenderCase(unittest.TestCase):
    """What every render test class shares: the module, the fixture, ways to find a box or a row on screen, and the
    check of one screen-table row (case)."""

    def check_cases(self, cases):
        for one in cases:
            with self.subTest(one["name"]):
                self.check_case(one)

    def check_case(self, c):
        entries = self.case_entries(c)
        if c["empty"] is not None:
            self.assertEqual(entries == [], c["empty"], [e[1] for e in entries])
        picked = [self.pick(entries, sel) for sel in c["before"]]
        self.assertEqual(picked, sorted(picked), c["before"])
        if c["line"] is None:
            row, text, x0 = None, "\n".join(e[1] for e in entries), 0
        else:
            row, text, x0 = entries[self.pick(entries, c["line"])]
        self.check_text(text, c)
        self.check_colours(row, text, x0, c)
        if c["count"]:
            needle, n = c["count"]
            self.assertEqual(sum(needle in e[1] for e in entries), n, [e[1] for e in entries])

    def case_entries(self, c):
        """(row, text, left column) for each row a case looks at."""
        if c["builds"] is not None:
            from codeteam2.deck.render._build_rows import _build_rows
            return [(row, row_text(row), 0) for row in _build_rows(c["builds"], math.inf)]
        snap = (c["snap"] or render_snapshot)()
        if c["tweak"]:
            c["tweak"](snap)
        view = dict(c["view"])
        rows = self.r.render(snap, view.pop("width", 120), **view)
        return [(row, row_text(row), 0) for row in rows] if c["box"] is None else self.box(rows, c["box"])

    def pick(self, entries, sel):
        """The index of the entry sel names: an index, or the one entry holding a substring or matching a pattern."""
        if isinstance(sel, int):
            return sel
        found = [n for n, e in enumerate(entries) if (sel in e[1] if isinstance(sel, str) else sel.search(e[1]))]
        self.assertEqual(len(found), 1, f"rows holding {sel!r}: {[e[1] for e in entries]}")
        return found[0]

    def check_text(self, text, c):
        seen = text.lower() if c["lower"] else text
        self.assertInOrder(text, *c["order"])
        for part in c["has"]:
            self.assertIn(part, seen)
        for part in c["absent"]:
            self.assertNotIn(part, seen)
        if c["regex"]:
            self.assertRegex(text, c["regex"])
        if c["not_regex"]:
            self.assertNotRegex(text, c["not_regex"])
        if c["exact"] is not None:
            self.assertEqual(text, c["exact"])

    def check_colours(self, row, text, x0, c):
        for needle, words, *after in c["colours"]:
            at = x0 + (text.index(after[0]) if after else 0)
            for word in words.split():
                self.assertWord(colour_of(row, needle, at), word, needle)
        for needle, word in c["uncoloured"]:
            self.assertFalse(has(colour_of(row, needle, x0), word), f"{needle!r} is {word} in {text!r}")
        for word in c["coloured"]:
            self.assertTrue("".join(t for t, colour in row if has(colour, word)).strip(), f"no {word} in {text!r}")

    def setUp(self):
        from codeteam2.deck import render
        self.r = render
        self.snap = render_snapshot()

    def rows(self, snap=None, width=120, **kwargs):
        return self.r.render(self.snap if snap is None else snap, width, **kwargs)

    def texts(self, snap=None, width=120, **kwargs):
        return [row_text(row) for row in self.rows(snap, width, **kwargs)]

    def screen(self, snap=None, width=120, **kwargs):
        return "\n".join(self.texts(snap, width, **kwargs))

    def box(self, rows, title):
        """The rows of the box titled `title`, top to bottom: (screen row, text cut to the box, left column)."""
        texts = [row_text(row) for row in rows]
        y, x0, x1 = find_box(texts, title)
        out = []
        for row, text in zip(rows[y:], texts[y:]):
            out.append((row, text[x0:x1 + 1], x0))
            if len(out) > 1 and text[x0:x0 + 1] == "╰":
                break
        return out

    def box_text(self, rows, title):
        return "\n".join(text for _, text, _ in self.box(rows, title))

    def line(self, box, needle):
        """The one box line holding needle: (screen row, box text, left column)."""
        found = [entry for entry in box if needle in entry[1]]
        self.assertEqual(len(found), 1, f"box lines holding {needle!r}: {[e[1] for e in box]}")
        return found[0]

    def assertInOrder(self, text, *parts):
        at = 0
        for part in parts:
            found = text.find(part, at)
            self.assertGreaterEqual(found, 0, f"{part!r} not after column {at} in {text!r}")
            at = found + len(part)

    def assertWord(self, colour, word, what=""):
        self.assertTrue(has(colour, word), f"{what}: colour {colour!r} lacks {word!r}")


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


class FakeDeckHerdr(Herdr):
    """A herdr whose run() is faked: each call's args are recorded, and the answers come from in-memory workspaces
    and panes. With `fail` set, every call raises it."""

    def __init__(self, workspaces, panes, fail=None):
        super().__init__("codeteam")
        self.workspaces, self.panes, self.fail = workspaces, panes, fail
        self.calls = []

    def run(self, *args, timeout=None, raw=False):
        self.calls.append(args)
        if self.fail:
            raise self.fail
        verb = args[:2]
        if verb == ("workspace", "list"):
            return {"workspaces": self.workspaces}
        if verb == ("workspace", "create"):
            self.workspaces.append({"workspace_id": "w2", "label": "deck"})
            self.panes.append({"pane_id": "p2", "workspace_id": "w2", "label": None})
            return {"workspace": {"workspace_id": "w2"}, "tab": {"tab_id": "t2"}, "root_pane": {"pane_id": "p2"}}
        if verb == ("pane", "list"):
            ws = args[3] if len(args) > 3 else None
            return {"panes": [p for p in self.panes if ws in (None, p["workspace_id"])]}
        if verb == ("pane", "rename"):
            for p in self.panes:
                if p["pane_id"] == args[2]:
                    p["label"] = args[3]
            return {}
        if verb == ("pane", "run"):
            return {}
        raise AssertionError(f"the deck made an unexpected herdr call: {args}")

    def verbs(self):
        return {call[:2] for call in self.calls}


class ReadOnlyHerdr:
    """The two herdr reads the deck makes (agent list, pane list), answered from a fixture."""

    def __init__(self, agents, panes):
        self.agents, self.panes = agents, panes

    def run(self, *args, timeout=None):
        if args[:2] == ("agent", "list"):
            return {"agents": self.agents}
        if args[:2] == ("pane", "list"):
            return {"panes": self.panes}
        raise AssertionError(f"the deck made an unexpected herdr call: {args}")


def write_manifest(path, product, worktree_root, repo):
    path.write_text(f'product = "{product}"\nrepo = {json.dumps(str(repo))}\nbase = "main"\n'
                    f'repo_name = "{product}"\nworktree_root = {json.dumps(str(worktree_root))}\n'
                    '[seats]\ncoordinator = "Coord"\n')


USER_TURN = {"type": "user", "message": {"content": "work"}}


def append_text(path, text):
    with open(path, "a") as f:
        f.write(text)


LANE_A_WORKING = {"a": {"status": "working", "state_since": NOW - 600, "sid": "sid-a"}}


def orc_team(root, repo_name="repo-tessa", state=None):
    """Team tessa (lane a) with state.json holding `state`: by default the orchestrator (sid-orc, launched in
    root/<repo_name>) and lane a (sid-a), both marked working in state.json. Returns (the folders collect() reads, the
    team's v2 folder, the orchestrator's launch folder)."""
    folders = {name: root / name for name in ("teams", "projects", "metrics")}
    queue = root / "run" / "queue"
    for folder in (*folders.values(), queue):
        folder.mkdir(parents=True)
    repo = root / repo_name
    write_manifest(folders["teams"] / "tessa.toml", "tessa", root / "team-tessa", repo)
    home = root / "team-tessa" / "team"
    (home / "v2" / "launch").mkdir(parents=True)
    (home / "team.json").write_text(json.dumps({"product": "tessa", "lanes": {"a": {"path": "."}}}))
    if state is None:
        state = {"orc": {"status": "working", "state_since": NOW - 600, "sid": "sid-orc"}, **LANE_A_WORKING}
    (home / "v2" / "state.json").write_text(json.dumps(state))
    (folders["projects"] / "-tessa").mkdir()
    return ({"teams_dir": folders["teams"], "projects_dir": folders["projects"], "metrics_dir": folders["metrics"],
             "queue_dir": queue, "state_dir": root / "empty-state"}, home / "v2", repo)


@contextmanager
def landing_scenario(root, case):
    """Create the land records and outside-boundary environment for a collect landing case."""
    dirs, _, _ = orc_team(root)
    land = root / "team-tessa" / "land"
    if case == "home":
        (dirs["teams_dir"] / "tessa.toml").write_text(
            f'product = "tessa"\nrepo = {json.dumps(str(root / "repo-tessa"))}\nbase = "main"\n')
        land = root / "devlop" / "team-tessa" / "land"
    two_teams = case in ("team-scope", "damaged", "manifest-conflict", "unscoped-no-manifest",
                         "dead-stage", "non-string-team")
    if two_teams:
        write_manifest(dirs["teams_dir"] / "alpha.toml", "alpha", root / "team-alpha", root / "repo-alpha")
        put_file(root / "team-alpha" / "team" / "team.json", json.dumps({"product": "alpha", "lanes": {}}))
    wo = "fix-docs" if two_teams else "a"
    lands = [land, root / "team-alpha" / "land"] if two_teams else [land]
    if case != "absent":
        for folder in lands:
            put_file(folder / "queue" / f"{wo}.json", json.dumps({"wos": [wo], "review": "pending",
                                                                  "queued": "2023-11-14T14:13:20-06:00"}))
            reviewers = "Kong" if case == "damaged" and folder != land else {"Kong": "pending"}
            put_file(folder / "reviews" / f"{wo}.json", json.dumps({"reviewers": reviewers,
                                                                    "requested": "2023-11-14T15:13:20-06:00"}))
    if case == "records":
        put_file(land / "queue" / "b.json", json.dumps({"wos": ["b"], "review": "pending", "hold": True}))
        put_file(land / "queue" / "c.json", json.dumps({"wos": ["c"], "review": "pending",
                                                       "hold": {"by": "Kong", "at": "2023-11-14T15:13:20-06:00",
                                                                "because": "review"}}))
        write_jsonl(land / "landed.log", [{"time": "2023-11-14T16:03:20-06:00", "promote": "abc", "to": "main"}])
        write_jsonl(land / "v55-published.jsonl", [{"time": "2023-11-14T16:08:20-06:00", "commit": "def"}])
    elif case == "invalid":
        put_file(land / "queue" / "broken.json", '{"wos":')
    elif case == "damaged":
        put_file(lands[1] / "queue" / "broken.json", json.dumps({"wos": 42, "review": "pending", "hold": True}))
    if case in ("running", "team-scope", "manifest-conflict", "unscoped-no-manifest",
                "dead-stage", "non-string-team"):
        stage = {"name": f"integration step of {wo}", "pid": 4242}
        if case in ("team-scope", "manifest-conflict"):
            stage["team"] = "/elsewhere/teams/alpha.toml"
        elif case == "non-string-team":
            stage["team"] = 7
        put_file(root / "run" / "restart" / "stages" / "integration.json", json.dumps(stage))
    manifest = "alpha" if case == "team-scope" else "tessa"
    args = "" if case == "unscoped-no-manifest" else f" /elsewhere/teams/{manifest}.toml"
    pid = 5151 if case == "dead-stage" else 4242
    ps = f" {pid} 00:10 python3 /elsewhere/bin/codeteam-land{args} queue-run\n"
    with patch.dict(os.environ, {"HOME": str(root)}), \
            patch("codeteam2.deck.collect._free_gb.disk_free_gib", return_value=100.0):
        yield dirs, ps


def task_lists_team(root, switch):
    """Team tessa with no lanes; its manifest's `[v2] status_lists` is `switch`, left out when None. Returns the
    teams folder collect() reads."""
    teams = root / "teams"
    teams.mkdir()
    manifest = teams / "tessa.toml"
    write_manifest(manifest, "tessa", root / "team-tessa", root / "repo")
    if switch is not None:
        append_text(manifest, f"[v2]\nstatus_lists = {str(switch).lower()}\n")
    (root / "team-tessa" / "team" / "v2" / "launch").mkdir(parents=True)
    (root / "team-tessa" / "team" / "team.json").write_text(json.dumps({"product": "tessa", "lanes": {}}))
    return teams


def fake_task_lists(monkeypatch, exceptions, summary, failure):
    """Installs a fake codeteam2.lists package (the loop's, outside the deck) whose exception_lines and
    milestone_lines return `exceptions` and `summary`. `failure` names the one that raises, or "missing" to leave
    exception_lines unimportable. Returns the two mocks by name."""
    package = ModuleType("codeteam2.lists")
    package.__path__ = []
    monkeypatch.setitem(sys.modules, "codeteam2.lists", package)
    calls = {}
    for name, result in (("exception_lines", exceptions), ("milestone_lines", summary)):
        module = ModuleType(f"codeteam2.lists.{name}")
        calls[name] = Mock(return_value=result, side_effect=RuntimeError("unavailable") if failure == name else None)
        setattr(module, name, calls[name])
        missing = failure == "missing" and name == "exception_lines"
        if not missing:
            setattr(package, name, module)
        monkeypatch.setitem(sys.modules, module.__name__, None if missing else module)
    return calls


def write_subagent(subs, agent_id, wt, finished, last_write):
    """Subagent agent_id's meta (working in wt) and transcript under subs, both last written at last_write."""
    meta = subs / f"agent-{agent_id}.meta.json"
    meta.write_text(json.dumps({"agentType": "coder", "description": "port the parser", "spawnDepth": 1,
                                "parentAgentId": None, "finished": finished, "inheritedWorktreePath": str(wt)}))
    os.utime(meta, (last_write, last_write))
    jsonl = subs / f"agent-{agent_id}.jsonl"
    write_jsonl(jsonl, [USER_TURN])
    os.utime(jsonl, (last_write, last_write))


def silent_lane_fixture(root, wt):
    """Team tessa with one working lane (session sid-a). Its one running subagent works in wt and last wrote 13
    minutes before NOW. Returns the folders collect() reads."""
    folders, _, _ = orc_team(root, state=LANE_A_WORKING)
    turns = folders["projects_dir"] / "-tessa"
    write_jsonl(turns / "sid-a.jsonl", [USER_TURN])
    subs = turns / "sid-a" / "subagents"
    subs.mkdir(parents=True)
    write_subagent(subs, "s1", wt, finished=False, last_write=NOW - 13 * MIN)
    return folders


def silent_lane_snapshot(collect, root, wt, ps_text="", **kwargs):
    herdr = ReadOnlyHerdr(agents=[{"pane_id": "p-a", "name": "tessa-a", "agent_status": "working"}],
                          panes=[{"pane_id": "p-a", "label": "tessa-a"}])
    return collect.collect(now=NOW, herdr=herdr, ps_text=ps_text,
                           **silent_lane_fixture(root, wt), **kwargs)


def lane_agent(snap):
    return snap["teams"][0]["sessions"][0]["agents"][0]


def quiet_disk_free(test):
    """Patches collect._free_gb's disk_free_gib to 100.0 GiB for the test's span: the real one runs osascript, a real
    process a unit test must not start."""
    patcher = patch("codeteam2.deck.collect._free_gb.disk_free_gib", return_value=100.0)
    patcher.start()
    test.addCleanup(patcher.stop)


class CollectEndToEndCase(unittest.TestCase):
    """collect() over a fixture tree: tessa is a codeteam2 team, bramble is still on v1. test_deck_collect's
    IntegrationTests and test_deck_session_row's SessionRowExistingKeysTests read its snapshot."""

    def setUp(self):
        from codeteam2.deck import collect
        from codeteam2.store import Store
        quiet_disk_free(self)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        dirs, v2, repo = orc_team(root, state={
            "orc": {"status": "working", "state_since": NOW - 600, "sid": "sid-orc"},
            "a": {"status": "blocked", "state_since": NOW - 300, "sid": "sid-a"}})
        write_manifest(dirs["teams_dir"] / "bramble.toml", "bramble", root / "team-bramble", root / "repo-bramble")
        (v2 / "up").touch()
        (v2 / "heartbeat").write_text(str(int(NOW - 5)))
        store = Store(v2 / "messages.db")
        mid = store.add("general", "Orc-Tessa", "REQUEST", "Coord-a", "a", "check the dialog")
        store.mark(mid, "held", "agent_blocked")
        store.db.close()
        write_jsonl(dirs["projects_dir"] / "-tessa" / "sid-orc.jsonl", [
            {"type": "user", "timestamp": iso(NOW - 700), "message": {"content": "[codeteam] hi"}},
            {"type": "assistant", "timestamp": iso(NOW - 690), "message": {"content": [{"type": "text", "text": "ok"}]}},
            {"type": "system", "subtype": "turn_duration", "timestamp": iso(NOW - 689)}])
        write_jsonl(dirs["metrics_dir"] / "repo-tessa.jsonl", [{
            "ts": iso(NOW - 60), "session_id": "sid-orc", "cwd": str(repo),
            "raw": {"session_id": "sid-orc", "context_window": {"used_percentage": 42.0,
                                                               "context_window_size": 1000000},
                    "cost": {"total_cost_usd": 3.2},
                    "prompt_cache": {"warm": True, "expires_at": NOW + 1200, "hit_ratio": 0.9},
                    "model": {"id": "claude-opus"}, "effort": {"level": "high"}}}])

        self.bramble_home = root / "team-bramble" / "team"
        self.bramble_home.mkdir(parents=True)
        (self.bramble_home / "team.json").write_text(json.dumps({"product": "bramble", "lanes": {}}))

        herdr = ReadOnlyHerdr(
            agents=[{"pane_id": "p-orc", "workspace_id": "w1", "name": "tessa-orc", "agent_status": "working"},
                    {"pane_id": "p-a", "workspace_id": "w1", "name": "tessa-a", "agent_status": "blocked"}],
            panes=[{"pane_id": "p-orc", "workspace_id": "w1", "label": "tessa-orc"},
                   {"pane_id": "p-a", "workspace_id": "w1", "label": "tessa-a"}])
        self.snap = collect.collect(now=NOW, herdr=herdr, ps_text="", **dirs)

    def _team(self, name):
        return next(t for t in self.snap["teams"] if t["name"] == name)

    def _session(self, team, name):
        return next(s for s in team["sessions"] if s["name"] == name)


# The collect readers' fixtures: the build queue's files and environment, a table row's file, and assert_same.
# The build queue's environment knobs; a queue test clears them (clear_queue_env) so the shell never leaks in.
QUEUE_ENV = ("CODETEAM_QUEUE_DIR", "CODETEAM_QUEUE_CONF", "CODETEAM_BUILD_BUDGET", "CODETEAM_BUILDQ_STALE",
             "CODETEAM_BUILDQ_LOAD_FILE")
# queue.toml in the layout zone/docs/INTERFACE.md gives. budget, load_max and swap_max are top-level keys the deck
# must ignore: the runner's state carries them, not the config.
QUEUE_TOML = """budget = 6
load_max = 36
swap_max = 0.9
retention_hours = 24

[classes.full]
guaranteed = 1
ceiling = 1

[classes.post]
guaranteed = 1
ceiling = 2

[classes.pre]
guaranteed = 1
ceiling = 2

[classes.dev]
guaranteed = 1
ceiling = 0
"""

# A table row's file content that is a folder where the reader expects a file.
DIR = object()


def put_job(queue, name, row):
    """Writes row as <name>.json under queue, as the runner does. The deck only reads it."""
    queue.mkdir(parents=True, exist_ok=True)
    path = queue / f"{name}.json"
    path.write_text(json.dumps(row))
    return path


def put_file(path, content):
    """A table row's file: text, bytes, or DIR for a folder in its place."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if content is DIR:
        path.mkdir()
    elif isinstance(content, bytes):
        path.write_bytes(content)
    else:
        path.write_text(content)
    return path


def tickets(rows):
    return [r["ticket"] for r in rows]


def clear_queue_env(test):
    """Removes the build queue's environment knobs for the test's span (patch.dict restores os.environ after it)."""
    patcher = patch.dict(os.environ)
    patcher.start()
    test.addCleanup(patcher.stop)
    for key in QUEUE_ENV:
        os.environ.pop(key, None)


def assert_same(test, got, want):
    """assertEqual, and identity for each True, False or None in want: 1 is not True, 0 is not False."""
    test.assertEqual(got, want)
    if want is None or isinstance(want, bool):
        test.assertIs(got, want)
    elif isinstance(want, dict):
        for key, value in want.items():
            if value is None or isinstance(value, bool):
                test.assertIs(got[key], value, key)


RUNNER_FIELDS = {"pid": 111, "beat": NOW - 5, "budget": 6, "used": 1.5, "load": 2.0, "load_max": 36, "swap": 0.1,
                 "swap_max": 0.9, "load_hold": False, "swap_hold": False}


def write_runner(path, **fields):
    """queue-runner.json as the runner writes it (RUNNER_FIELDS, with the given fields replaced)."""
    path.write_text(json.dumps({**RUNNER_FIELDS, **fields}))
    return path


BOUNDARY = {"type": "system", "subtype": "compact_boundary"}


def metrics_row(sid, ts, cost, cwd, pad=0):
    """A status-line record of session sid: its time, its cost so far, and its folder (raw.cwd)."""
    raw = {"session_id": sid, "cwd": str(cwd), "cost": {"total_cost_usd": cost}}
    if pad:
        raw["pad"] = "x" * pad
    return {"ts": iso(ts), "session_id": sid, "cwd": str(cwd), "raw": raw}


def orc_team_snapshot(collect, dirs):
    herdr = ReadOnlyHerdr(
        agents=[{"pane_id": "p-orc", "name": "tessa-orc", "agent_status": "working"},
                {"pane_id": "p-a", "name": "tessa-a", "agent_status": "working"}],
        panes=[{"pane_id": "p-orc", "label": "tessa-orc"}, {"pane_id": "p-a", "label": "tessa-a"}])
    return collect.collect(now=NOW, herdr=herdr, ps_text="", **dirs)


def fresh_messages(path, now):
    """A messages.db summary read as a refresh reads it, on a new Cache; None when the database is unreadable or
    missing."""
    from codeteam2.deck.collect._messages import _messages
    from codeteam2.deck.collect.cache import Cache
    return _messages(SimpleNamespace(now=now, cache=Cache()), path)


def last_records(path):
    """The JSON object records of the whole lines in the file's last TAIL bytes, read plainly from the whole file: the
    line the window cuts is dropped (kept when the byte before the window ends a line), an unfinished last line is
    left out, and a line that is not a JSON object is skipped."""
    from codeteam2.deck.collect._read_new import TAIL
    data = Path(path).read_bytes()
    window = data[-TAIL:]
    if len(data) > TAIL and data[-TAIL - 1:-TAIL] != b"\n":
        window = window[window.find(b"\n") + 1:] if b"\n" in window else b""
    records = []
    for line in window[:window.rfind(b"\n") + 1].split(b"\n")[:-1]:
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if isinstance(record, dict):
            records.append(record)
    return records


class CollectReaderCase(unittest.TestCase):
    """A tempdir root (self.root) and the collect package (self.c) for a reader's tests; _mail seeds a messages.db."""

    def setUp(self):
        from codeteam2.deck import collect
        self.c = collect
        quiet_disk_free(self)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def _mail(self):
        from codeteam2.store import Store
        path = self.root / "mail" / "messages.db"
        store = Store(path)
        self.addCleanup(store.db.close)
        return path, seed_messages(store), store


class QueueReadCase(unittest.TestCase):
    """A tempdir root and no build queue environment knobs, for the queue readers' tests."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        clear_queue_env(self)


class CacheRefreshCase(unittest.TestCase):
    """The fixture team (lane a working in herdr; its subagent s1 silent for 13 minutes in wt) and one Cache shared by
    every refresh() of a test."""

    def setUp(self):
        from codeteam2.deck import collect
        from codeteam2.store import Store
        self.c = collect
        quiet_disk_free(self)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.wt = root / "wt-a"
        folders = silent_lane_fixture(root, self.wt)
        self.teams, self.projects = folders["teams_dir"], folders["projects_dir"]
        self.metrics, self.queue = folders["metrics_dir"], folders["queue_dir"]
        self.home = root / "team-tessa" / "team"
        self.team_json = self.home / "team.json"
        self.touch(self.team_json, NOW - 600)
        self.state = self.home / "v2" / "state.json"
        self.touch(self.state, NOW - 600)
        self.store = Store(self.home / "v2" / "messages.db")
        self.addCleanup(self.store.db.close)
        self.transcript = self.projects / "-tessa" / "sid-a.jsonl"
        self.subs = self.projects / "-tessa" / "sid-a" / "subagents"
        self.touch(self.subs, NOW - 13 * MIN)
        self.cache = collect.Cache()

    def touch(self, path, at):
        """A distinct mtime, so a test never depends on the clock's resolution."""
        os.utime(path, (at, at))

    def write_lanes(self, keys, at):
        self.team_json.write_text(json.dumps({"product": "tessa", "lanes": {k: {"path": "."} for k in keys}}))
        self.touch(self.team_json, at)

    def refresh(self, at, ps_text="", lanes=("a",)):
        """One collect() over the shared cache at time `at`; herdr shows each of `lanes` working."""
        herdr = ReadOnlyHerdr(
            agents=[{"pane_id": f"p-{k}", "name": f"tessa-{k}", "agent_status": "working"} for k in lanes],
            panes=[{"pane_id": f"p-{k}", "label": f"tessa-{k}"} for k in lanes])
        return self.c.collect(teams_dir=self.teams, now=at, herdr=herdr, ps_text=ps_text, queue_dir=self.queue,
                              metrics_dir=self.metrics,
                              projects_dir=self.projects, cache=self.cache, state_dir=self.teams.parent / "empty-state")

    def row(self, snap, key="a"):
        return next(s for s in snap["teams"][0]["sessions"] if s["key"] == key)

    def subagent(self, snap, agent_id="s1"):
        return next(a for a in self.row(snap)["agents"] if a["id"] == agent_id)

    def summary(self, row):
        """The fields that do not move with the clock: a cache hit must keep them."""
        return {"transcript_state": row["transcript_state"], "transcript_mtime": row["transcript_mtime"],
                "herdr": row["herdr"], "mail": row["mail"], "recent": row["recent"],
                "agents": [(a["id"], a["finished"], a["last_state"], a["last_write"], a["tokens"])
                           for a in row["agents"]]}


# Transcript records for the turn readers (recent_trace, turn_stats, turns_left) and the session row.
def user(text="go"):
    return {"type": "user", "message": {"role": "user", "content": text}}


def user_blocks(*blocks):
    return {"type": "user", "message": {"role": "user", "content": list(blocks)}}


def tool_result(tool_id="t"):
    return {"type": "tool_result", "tool_use_id": tool_id, "content": "ok"}


def text(words="ok"):
    return {"type": "text", "text": words}


def assistant(mid, out=0, inp=0, read=0, create=0, tools=()):
    blocks = [{"type": "tool_use", "id": f"{mid}-{name}", "name": name, "input": {}} for name in tools] or [text()]
    usage = {"input_tokens": inp, "cache_read_input_tokens": read, "cache_creation_input_tokens": create,
             "output_tokens": out}
    return {"type": "assistant", "message": {"id": mid, "role": "assistant", "content": blocks, "usage": usage}}


def synthetic(mid):
    """What Claude Code writes on an API error: an assistant record of model <synthetic> with all-zero usage."""
    rec = assistant(mid)
    rec["message"]["model"] = "<synthetic>"
    rec["message"]["content"] = [text("API Error: overloaded")]
    return rec


def outputs(entries):
    return [e if e.get("compacted") else e["output"] for e in entries]


def records_with_contexts(*contexts):
    """One turn per context size (its input tokens); "C" is a compaction between turns."""
    records = []
    for i, ctx in enumerate(contexts):
        if ctx == "C":
            records.append(BOUNDARY)
        else:
            records += [user(), assistant(f"m{i}", out=1, inp=ctx)]
    return records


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


WEB = Path(__file__).resolve().parent.parent / "codeteam2" / "deck" / "web"
JS = WEB / "js"
NODE = shutil.which("node")
needs_node = unittest.skipUnless(NODE, "node is not installed")
BASE_UI = {"cursor": 0, "expanded": [], "allAgents": False, "teamAgents": False, "teamFilter": None, "flash": [],
           "motion": False}


def call_js(module, export, *args):
    """export(*args) from web/js/<module>, run by node with the arguments passed as JSON on stdin; its JSON result."""
    script = (f"import {{ {export} }} from {json.dumps((JS / module).as_uri())};\n"
              "let input = '';\n"
              "process.stdin.setEncoding('utf8');\n"
              "process.stdin.on('data', (chunk) => { input += chunk; });\n"
              f"process.stdin.on('end', () => {{ process.stdout.write(JSON.stringify({export}(...JSON.parse(input)))); }});\n")
    done = subprocess.run([NODE, "--input-type=module", "-e", script], input=json.dumps(list(args)),
                          capture_output=True, text=True)
    if done.returncode:
        raise AssertionError(f"node failed on {module}.{export}:\n{done.stderr}")
    return json.loads(done.stdout)


def snapshot():
    """The golden fixture as the page receives it: through JSON, as /snapshot.json serves it."""
    return json.loads(json.dumps(render_snapshot()))


class Elements(HTMLParser):
    """Every element of a markup string as {tag, attrs, start, markup, text}; text has each tag as a space,
    entities unescaped and whitespace collapsed."""
    VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}

    def __init__(self, markup):
        super().__init__(convert_charrefs=True)
        self.markup, self.found, self.open = markup, [], []
        self.lines = [0] + [i + 1 for i, c in enumerate(markup) if c == "\n"]
        self.feed(markup)
        self.close()

    def _at(self):
        line, col = self.getpos()
        return self.lines[line - 1] + col

    def handle_starttag(self, tag, attrs):
        for el in self.open:
            el["text"].append(" ")
        if tag not in self.VOID:
            self.open.append({"tag": tag, "attrs": dict(attrs), "start": self._at(), "text": []})

    def handle_endtag(self, tag):
        while self.open:
            el = self.open.pop()
            el["markup"] = self.markup[el["start"]:self._at() + len(f"</{tag}>")]
            el["text"] = " ".join("".join(el["text"]).split())
            self.found.append(el)
            if el["tag"] == tag:
                break
        for el in self.open:
            el["text"].append(" ")

    def handle_data(self, data):
        for el in self.open:
            el["text"].append(data)


def classes(el):
    return (el["attrs"].get("class") or "").split()


def has_token(text, fact):
    """Match a fact as a whole token, not as part of a larger count or word."""
    return re.search(rf"(?<![0-9A-Za-z]){re.escape(fact)}(?![0-9A-Za-z])", text) is not None


def split_parts(markup):
    elements = Elements(markup).found
    splits = [el for el in elements if "split" in classes(el)]
    assert len(splits) == 1
    split = splits[0]
    parts = {name: [el for el in elements if name in classes(el)
                    and split["start"] < el["start"] < split["start"] + len(split["markup"])]
             for name in ("split-l", "split-r")}
    assert all(len(part) == 1 for part in parts.values())
    return split, parts["split-l"][0], parts["split-r"][0]


def rows_of(markup):
    return sorted((el for el in Elements(markup).found if "row" in classes(el)), key=lambda el: el["start"])


def panel(markup, name):
    return next((el for el in Elements(markup).found if el["attrs"].get("data-panel") == name), None)

# The home-neutral fixtures: team tessa under a home folder, with every folder collect() reads holding something
# the snapshot shows and the manifest naming its repo and worktree_root with ~, and the `home` pytest fixture that
# makes HOME a tmp folder. test_deck_home_expansion and integration/test_deck_home_neutral use them.
# Where each folder sits under home: the ~/<rel> path a test passes for it.
# metrics_dir is collect's default folder, so a test that gives neither it nor $CLAUDE_METRICS_DIR reads it too.
REL = {"teams_dir": "teams", "projects_dir": "projects", "metrics_dir": "devlop/ddfactory/control/gauntlet/statusline",
       "queue_dir": "run/queue", "state_dir": "state", "tasks_dir": "tasks", "queue_conf": "conf.toml"}
MILESTONES = [{"id": "2", "subject": "Plan", "status": "completed"}]
SAVINGS = [{"team": "other", "total": 15, "tools": {"ts": 15}}]


@pytest.fixture
def home(tmp_path, monkeypatch):
    """HOME is tmp_path (so Path.home() is), with none of the deck's path variables set and the free-space probe
    answering 100 GiB."""
    monkeypatch.setenv("HOME", str(tmp_path))
    for key in ("CODETEAM_QUEUE_DIR", "CODETEAM_QUEUE_CONF", "CLAUDE_METRICS_DIR", "CODETEAM_DECK_LOG"):
        monkeypatch.delenv(key, raising=False)
    # The package's name _free_gb is the function it imports, so the module is fetched by its full name.
    monkeypatch.setattr(importlib.import_module("codeteam2.deck.collect._free_gb"), "disk_free_gib",
                        lambda *a, **k: 100.0)
    return tmp_path


def home_fixture(home):
    """The folders collect() reads, as absolute paths under home (a dict of collect's keyword arguments)."""
    dirs, _, repo = orc_team(home)
    (dirs["teams_dir"] / "tessa.toml").write_text(
        'product = "tessa"\nrepo = "~/repo-tessa"\nbase = "main"\nrepo_name = "tessa"\n'
        'worktree_root = "~/team-tessa"\n[v2]\nstatus_lists = true\n')
    transcript = dirs["projects_dir"] / "-tessa" / "sid-orc.jsonl"
    write_jsonl(transcript, [{"type": "user", "timestamp": iso(NOW - 700), "message": {"content": "hi"}}])
    os.utime(transcript, (NOW - 689, NOW - 689))
    metrics = home / REL["metrics_dir"]
    metrics.mkdir(parents=True)
    write_jsonl(metrics / "repo-tessa.jsonl", [{
        "ts": iso(NOW - 60), "session_id": "sid-orc", "cwd": str(repo),
        "raw": {"session_id": "sid-orc", "context_window": {"used_percentage": 42.0, "context_window_size": 1000000},
                "cost": {"total_cost_usd": 3.2}, "model": {"id": "claude-opus"}}}])
    put_job(dirs["queue_dir"], "t1", job("t1", submitted=NOW - 60))
    (home / REL["queue_conf"]).write_text("[classes.full]\nceiling = 9\n")
    (home / "tasks" / "tessa-milestones").mkdir(parents=True)
    (home / "tasks" / "tessa-milestones" / "2.json").write_text(
        '{"id":"2", "subject":"Plan", "status":"completed"}')
    (home / "state" / "tessera").mkdir(parents=True)
    write_jsonl(home / "state" / "tessera" / "savings.jsonl", [{
        "session": "Coord-a", "time": dt.datetime.fromtimestamp(NOW - 60, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "folder": "/elsewhere", "output_tokens": 10,
        "baseline_tokens": 25}])
    return {key: home / rel for key, rel in REL.items()}


def seen(snap):
    """What the snapshot shows from each folder home_fixture fills, keyed by the folder's collect argument."""
    team = snap["teams"][0] if snap["teams"] else {}
    orc = next((s for s in team.get("sessions", []) if s["key"] == "orc"), {})
    queues = snap["builds"]["queues"]
    return {"teams_dir": [t["name"] for t in snap["teams"]],
            "projects_dir": orc.get("transcript_mtime"),
            "metrics_dir": (orc.get("cost") or {}).get("session_usd"),
            "queue_dir": [tickets(queue_class(q, "full")["queued"]) for q in queues],
            "queue_conf": [queue_class(q, "full")["ceiling"] for q in queues],
            "tasks_dir": team.get("milestones"),
            "state_dir": snap.get("savings", [{}])[0].get("teams")}


# What seen() gives when every folder was read: written out from home_fixture's contents.
SEEN = {"teams_dir": ["tessa"], "projects_dir": NOW - 689, "metrics_dir": 3.2, "queue_dir": [["t1"]],
        "queue_conf": [9], "tasks_dir": MILESTONES, "state_dir": SAVINGS}
