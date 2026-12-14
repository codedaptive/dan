"""Deck program fixtures, web test helpers, and assertions that call the renderer."""
from conftest import deck_inputs
from dan.testing.deck import (
    HOUR, MIN, NOW, ReadOnlyHerdr, colour_of, find_box, has, iso, job, mailbox, queue_class, render_snapshot,
    row_text
)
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


def write_jsonl(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))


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
            from dan.deck.render._build_rows import _build_rows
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
        from dan.deck.render import render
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


class FakeDeckHerdr:
    """A herdr whose run() is faked: each call's args are recorded, and the answers come from in-memory workspaces
    and panes. With `fail` set, every call raises it."""

    def __init__(self, workspaces, panes, fail=None):
        self.spaces, self.layout, self.fail = workspaces, panes, fail
        self.calls = []

    def run(self, *args, timeout=None, raw=False):
        self.calls.append(args)
        if self.fail:
            raise self.fail
        verb = args[:2]
        if verb == ("workspace", "list"):
            return {"workspaces": self.spaces}
        if verb == ("workspace", "create"):
            self.spaces.append({"workspace_id": "w2", "label": "deck"})
            self.layout.append({"pane_id": "p2", "workspace_id": "w2", "label": None})
            return {"workspace": {"workspace_id": "w2"}, "tab": {"tab_id": "t2"}, "root_pane": {"pane_id": "p2"}}
        if verb == ("pane", "list"):
            ws = args[3] if len(args) > 3 else None
            return {"panes": [p for p in self.layout if ws in (None, p["workspace_id"])]}
        if verb == ("pane", "rename"):
            for p in self.layout:
                if p["pane_id"] == args[2]:
                    p["label"] = args[3]
            return {}
        if verb == ("pane", "run"):
            return {}
        raise AssertionError(f"the deck made an unexpected herdr call: {args}")

    def workspaces(self):
        return self.run("workspace", "list")["workspaces"]

    def panes(self, workspace):
        return self.run("pane", "list", "--workspace", workspace)["panes"]

    def workspace_create(self, cwd, label):
        return self.run("workspace", "create", "--cwd", cwd, "--label", label, "--no-focus")

    def pane_rename(self, pane, label):
        self.run("pane", "rename", pane, label)

    def pane_run(self, pane, command):
        self.run("pane", "run", pane, command)

    def verbs(self):
        return {call[:2] for call in self.calls}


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
            patch("conftest.volume_reading", return_value=100.0):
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
    """Installs a fake dan.lists.reports package (the loop's, outside the deck) whose exception_lines and
    milestone_lines return `exceptions` and `summary`. `failure` names the one that raises, or "missing" to leave
    exception_lines unimportable. Returns the two mocks by name."""
    module = ModuleType("dan.lists.reports")
    monkeypatch.setitem(sys.modules, module.__name__, None if failure == "missing" else module)
    calls = {}
    for name, result in (("exception_lines", exceptions), ("milestone_lines", summary)):
        calls[name] = Mock(return_value=result, side_effect=RuntimeError("unavailable") if failure == name else None)
        setattr(module, name, calls[name])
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
    return collect.collect(deck_inputs(), now=NOW, herdr=herdr, ps_text=ps_text,
                           **silent_lane_fixture(root, wt), **kwargs)


def lane_agent(snap):
    return snap["teams"][0]["sessions"][0]["agents"][0]


def quiet_disk_free(test):
    """Patches collect._free_gb's disk_free_gib to 100.0 GiB for the test's span: the real one runs osascript, a real
    process a unit test must not start."""
    patcher = patch("conftest.volume_reading", return_value=100.0)
    patcher.start()
    test.addCleanup(patcher.stop)


class CollectEndToEndCase(unittest.TestCase):
    """collect() over a fixture tree: tessa is a codeteam2 team, bramble is still on v1. test_deck_collect's
    IntegrationTests and test_deck_session_row's SessionRowExistingKeysTests read its snapshot."""

    def setUp(self):
        from dan.deck.collect import snapshot as collect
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
        store, inputs = mailbox(v2 / "messages.db", deck_inputs())
        mid = store.add("general", "Orc-Tessa", "REQUEST", "Coord-a", "a", "check the dialog")
        store.mark(mid, "held", "agent_blocked")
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
        self.snap = collect.collect(inputs, now=NOW, herdr=herdr, ps_text="", **dirs)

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


def orc_team_snapshot(collect, dirs, inputs=None):
    herdr = ReadOnlyHerdr(
        agents=[{"pane_id": "p-orc", "name": "tessa-orc", "agent_status": "working"},
                {"pane_id": "p-a", "name": "tessa-a", "agent_status": "working"}],
        panes=[{"pane_id": "p-orc", "label": "tessa-orc"}, {"pane_id": "p-a", "label": "tessa-a"}])
    return collect.collect(inputs or deck_inputs(), now=NOW, herdr=herdr, ps_text="", **dirs)


def fresh_messages(path, now, inputs=None):
    """A messages.db summary read as a refresh reads it, on a new Cache; None when the database is unreadable or
    missing."""
    from dan.deck.collect._messages import _messages
    from dan.deck.collect.cache import Cache
    return _messages(inputs or deck_inputs(), SimpleNamespace(now=now, cache=Cache()), path)


def last_records(path):
    """The JSON object records of the whole lines in the file's last TAIL bytes, read plainly from the whole file: the
    line the window cuts is dropped (kept when the byte before the window ends a line), an unfinished last line is
    left out, and a line that is not a JSON object is skipped."""
    from dan.deck.collect._read_new import TAIL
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
    """A tempdir root (self.root) and the collect package (self.c) for a reader's tests."""

    def setUp(self):
        from dan.deck.collect import snapshot as collect
        self.c = collect
        quiet_disk_free(self)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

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
        from dan.deck.collect import snapshot as collect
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
        self.store, self.inputs = mailbox(self.home / "v2" / "messages.db", deck_inputs())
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
        return self.c.collect(self.inputs, teams_dir=self.teams, now=at, herdr=herdr, ps_text=ps_text, queue_dir=self.queue,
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


WEB = Path(__file__).resolve().parents[2] / "lib/dan/deck/web"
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
    monkeypatch.setattr(importlib.import_module("conftest"), "volume_reading",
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
