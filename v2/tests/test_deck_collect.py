"""Tests for collect() (collect/__init__.py) end to end over fixture folders: the build queue in the snapshot, the
team rows, and a silent subagent's stalled flag. Every path is a tempdir fixture, herdr is a fake and ps is text: no
live team, no herdr, no git, no network. Each reader has its own test file (test_deck_<reader>.py).
"""
import contextlib
import json
import os
import sys
from types import ModuleType
from unittest.mock import Mock, patch

import pytest

from deck_support import (NOW, QUEUE_TOML, RUNNER_KEYS, CollectEndToEndCase, CollectReaderCase, QueueReadCase,
                          ReadOnlyHerdr, assert_same, job, put_file, put_job, queue_class, quiet_disk_free,
                          silent_lane_fixture, tickets, write_manifest, write_runner)

# A ps listing in which the build queue's runner (pid 111) is alive.
PS_RUNNER = "  111 00:10 codeteam-buildq\n"


@pytest.mark.parametrize(
    "switch,exceptions,summary,failure,expected",
    [
        pytest.param(True, ["stalled: #3 Ship the panel (5h)"], ["M9 open 1 in progress 2 done 3 stalled 0"], None,
                     {"exceptions": ["stalled: #3 Ship the panel (5h)"],
                      "summary": ["M9 open 1 in progress 2 done 3 stalled 0"]}, id="both"),
        pytest.param(True, ["stalled: #3 Ship the panel (5h)"], [], None,
                     {"exceptions": ["stalled: #3 Ship the panel (5h)"], "summary": []}, id="exceptions-only"),
        pytest.param(True, [], ["M9 open 1 in progress 2 done 3 stalled 0"], None,
                     {"exceptions": [], "summary": ["M9 open 1 in progress 2 done 3 stalled 0"]}, id="summary-only"),
        pytest.param(True, [], [], None, None, id="both-empty"),
        pytest.param(False, ["stalled"], ["M9"], None, None, id="switch-off"),
        pytest.param(None, ["stalled"], ["M9"], None, None, id="switch-absent"),
        pytest.param(True, [], [], "missing", "?", id="module-missing"),
        pytest.param(True, [], [], "exception_lines", "?", id="exceptions-raise"),
        pytest.param(True, [], [], "milestone_lines", "?", id="summary-raises"),
    ],
)
def test_collect_task_lists(tmp_path, monkeypatch, switch, exceptions, summary, failure, expected):
    from codeteam2.deck.collect import collect
    from codeteam2.team import Team

    teams = tmp_path / "teams"
    teams.mkdir()
    manifest = teams / "tessa.toml"
    write_manifest(manifest, "tessa", tmp_path / "team-tessa", tmp_path / "repo")
    if switch is not None:
        with manifest.open("a") as f:
            f.write(f"[v2]\nstatus_lists = {str(switch).lower()}\n")
    (tmp_path / "team-tessa" / "team" / "v2" / "launch").mkdir(parents=True)
    (tmp_path / "team-tessa" / "team" / "team.json").write_text(json.dumps({"product": "tessa", "lanes": {}}))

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
    with patch("codeteam2.deck.collect._team_row.disk_free_gib", return_value=100.0):
        row = collect(teams_dir=teams, now=NOW, herdr=ReadOnlyHerdr([], []), ps_text="",
                      queue_dir=tmp_path / "queue", metrics_dir=tmp_path / "metrics",
                      projects_dir=tmp_path / "projects", tasks_dir=tmp_path / "tasks",
                      state_dir=tmp_path / "state")["teams"][0]
    if expected is None:
        assert "task_lists" not in row
    else:
        assert row.get("task_lists") == expected
    if failure == "missing":
        assert "error" not in row
    if not switch:
        assert all(not call.called for call in calls.values())
    elif failure is None:
        for call in calls.values():
            call.assert_called_once()
            team, now = call.call_args.args
            assert isinstance(team, Team)
            assert team.product == "tessa"
            assert now == NOW


@pytest.mark.parametrize("source", ["list", "environment", "discovery", "list-conf", "environment-conf"])
def test_collect_multiple_queues(tmp_path, monkeypatch, source):
    from codeteam2.deck.collect import collect

    for key in ("CODETEAM_QUEUE_DIR", "CODETEAM_QUEUE_CONF"):
        monkeypatch.delenv(key, raising=False)
    alpha, beta = (tmp_path / name / "run" / "queue" for name in ("alpha", "beta"))
    missing, empty = tmp_path / "missing" / "run" / "queue", tmp_path / "empty" / "run" / "queue"
    empty.mkdir(parents=True)
    put_job(alpha, "alpha-ticket", job("alpha-ticket", submitted=NOW - 60))
    put_job(beta, "beta-ticket", job("beta-ticket", submitted=NOW - 30))
    (alpha.parent / "queue.toml").write_text("[classes.full]\nceiling = 2\n")
    (beta.parent / "queue.toml").write_text("[classes.full]\nceiling = 3\n")
    write_runner(alpha.parent / "queue-runner.json", budget=4)
    write_runner(beta.parent / "queue-runner.json", budget=7)
    override = tmp_path / "override.toml"
    override.write_text("[classes.full]\nceiling = 9\n")
    teams = tmp_path / "teams"
    teams.mkdir()
    write_manifest(teams / "beta.toml", "beta", tmp_path / "team-beta", tmp_path / "beta")
    kwargs = {}
    if source.startswith("list"):
        kwargs["queue_dir"] = [alpha, missing, empty, beta]
    elif source.startswith("environment"):
        monkeypatch.setenv("CODETEAM_QUEUE_DIR", os.pathsep.join(map(str, (alpha, missing, empty, beta))))
    if source == "discovery":
        monkeypatch.setattr("codeteam2.deck.collect.CT_HOME", tmp_path / "home")
        put_job(tmp_path / "home" / "run" / "queue", "home-ticket", job("home-ticket", submitted=NOW - 45))
    if source == "list-conf":
        kwargs["queue_conf"] = override
    elif source == "environment-conf":
        monkeypatch.setenv("CODETEAM_QUEUE_CONF", str(override))
    with patch("codeteam2.deck.collect._team_row.disk_free_gib", return_value=100.0):
        snap = collect(teams_dir=teams, now=NOW, herdr=ReadOnlyHerdr([], []), ps_text=PS_RUNNER,
                       metrics_dir=tmp_path / "metrics", projects_dir=tmp_path / "projects",
                       state_dir=tmp_path / "state", **kwargs)
    assert "queue" not in snap["builds"]
    queues = snap["builds"]["queues"]
    if source != "discovery":
        assert [q["label"] for q in queues] == ["alpha", "beta"]
        assert [tickets(queue_class(q, "full")["queued"]) for q in queues] == [
            ["alpha-ticket"], ["beta-ticket"]]
        assert all(set(q) == {"label", "unknown", "runner", "classes"} for q in queues)
        assert [q["runner"]["budget"] for q in queues] == [4, 7]
        assert [queue_class(q, "full")["ceiling"] for q in queues] == (
            [9, 3] if source.endswith("-conf") else [2, 3])
    else:
        assert [q["label"] for q in queues] == ["home", "beta"]
        assert [tickets(queue_class(q, "full")["queued"]) for q in queues] == [
            ["home-ticket"], ["beta-ticket"]]


class QueueCollectTests(QueueReadCase):
    """collect() over a fixture run/ folder: the snapshot's builds["queues"], the job fields that never reach the
    snapshot, CODETEAM_QUEUE_DIR and CODETEAM_QUEUE_CONF, and the deck writing nothing under run/."""

    def setUp(self):
        super().setUp()
        from codeteam2.deck import collect
        self.c = collect
        quiet_disk_free(self)
        self.run = self.root / "run"
        self.queue = self.run / "queue"
        self.queue.mkdir(parents=True)
        (self.run / "queue.toml").write_text(QUEUE_TOML)
        self.teams = self.root / "teams"
        self.projects = self.root / "projects"
        self.metrics = self.root / "metrics"
        for d in (self.teams, self.projects, self.metrics):
            d.mkdir()
        self.herdr = ReadOnlyHerdr(agents=[], panes=[])

    def snapshot(self, now=NOW, cache=None):
        return self.c.collect(teams_dir=self.teams, now=now, herdr=self.herdr, ps_text=PS_RUNNER,
                              queue_dir=self.queue, metrics_dir=self.metrics, projects_dir=self.projects, cache=cache,
                              state_dir=self.root / "empty-state")

    def record_run(self):
        """Every path under run/ with its kind, bytes and mtime: a write, a new file or a moved mtime shows here."""
        return {p: (p.is_dir(), p.read_bytes() if p.is_file() else None, p.stat().st_mtime_ns)
                for p in [self.run, *sorted(self.run.rglob("*"))]}

    def test_collect_gives_the_queue_the_contract_shape_and_no_job_env_or_command(self):
        put_job(self.queue, "r1", job("r1", state="running", started=NOW - 60, pid=111, cost=2.5, team="tessa",
                                      env={"ZONE_TOKEN": "env-marker-4417"},
                                      command="make zone-test-one DIR=cmd-marker-9021"))
        snap = self.snapshot()
        self.assertNotIn("slots", snap["builds"])
        queue = snap["builds"]["queues"][0]
        self.assertEqual(set(queue), {"label", "unknown", "runner", "classes"})
        self.assertEqual(queue["unknown"], 0)
        self.assertEqual(set(queue["runner"]), RUNNER_KEYS)
        self.assertEqual([c["class"] for c in queue["classes"]], ["full", "post", "pre", "dev"])
        for c in queue["classes"]:
            with self.subTest(cls=c["class"]):
                self.assertEqual(set(c), {"class", "guaranteed", "ceiling", "held", "running", "queued", "waits",
                                          "broken"})
                self.assertEqual(set(c["waits"]), {"n", "median_s", "max_s", "window_h"})
        running = queue_class(queue, "full")["running"]
        self.assertEqual(tickets(running), ["r1"])
        self.assertTrue({"running_s", "pid_alive", "ticket", "team", "cost"} <= set(running[0]), running[0])
        text = json.dumps(snap)
        self.assertNotIn("env-marker-4417", text)
        self.assertNotIn("cmd-marker-9021", text)

    def test_collect_finds_the_queue_and_its_config(self):
        """Each row: the environment (paths relative to the row's folder, which is also CT_HOME), whether
        collect is given queue_dir (run/queue) and queue_conf, the files written, and what the first queue gives:
        the full class's running tickets or its ceiling."""
        rows = [
            ("CODETEAM_QUEUE_DIR when no queue_dir is given", {"CODETEAM_QUEUE_DIR": "run/queue"}, False, None,
             {"run/queue/env-job.json": job("env-job", state="running", started=NOW - 60, pid=111)},
             "running", ["env-job"]),
            ("an empty CODETEAM_QUEUE_DIR means unset and the run queue is read", {"CODETEAM_QUEUE_DIR": ""}, False,
             None, {"run/queue/run-job.json": job("run-job", state="running", started=NOW - 60, pid=111)},
             "running", ["run-job"]),
            ("an explicit queue_dir beats CODETEAM_QUEUE_DIR", {"CODETEAM_QUEUE_DIR": "other/queue"}, True, None,
             {"other/queue/other-job.json": job("other-job", state="running", started=NOW - 60, pid=111),
              "run/queue/mine.json": job("mine", state="running", started=NOW - 60, pid=111)},
             "running", ["mine"]),
            ("CODETEAM_QUEUE_CONF points the config elsewhere", {"CODETEAM_QUEUE_CONF": "elsewhere.toml"}, True, None,
             {"elsewhere.toml": "[classes.full]\nguaranteed = 1\nceiling = 5\n"}, "ceiling", 5),
            ("an explicit queue_conf beats CODETEAM_QUEUE_CONF", {"CODETEAM_QUEUE_CONF": "env.toml"}, True,
             "explicit.toml", {"explicit.toml": "[classes.full]\nceiling = 3\n",
                               "env.toml": "[classes.full]\nceiling = 5\n"}, "ceiling", 3),
            ("an empty CODETEAM_QUEUE_CONF means unset and the queue.toml beside the queue is read",
             {"CODETEAM_QUEUE_CONF": ""}, True, None,
             {"run/queue.toml": "[classes.full]\nguaranteed = 1\nceiling = 4\n"}, "ceiling", 4),
        ]
        for i, (name, env, given_dir, given_conf, files, field, want) in enumerate(rows):
            root = self.root / f"row-{i}"
            (root / "run" / "queue").mkdir(parents=True)
            (root / "run" / "queue.toml").write_text(QUEUE_TOML)
            if field == "ceiling":
                put_job(root / "run" / "queue", "config-job", job("config-job"))
            for rel, content in files.items():
                put_file(root / rel, json.dumps(content) if isinstance(content, dict) else content)
            kwargs = {"queue_dir": root / "run" / "queue"} if given_dir else {}
            if given_conf:
                kwargs["queue_conf"] = root / given_conf
            with self.subTest(name), patch("codeteam2.deck.collect.CT_HOME", root), \
                    patch.dict(os.environ, {k: v and str(root / v) for k, v in env.items()}):
                snap = self.c.collect(teams_dir=self.teams, now=NOW, herdr=self.herdr, ps_text=PS_RUNNER,
                                      metrics_dir=self.metrics, projects_dir=self.projects,
                                      state_dir=self.root / "empty-state", **kwargs)
                full = queue_class(snap["builds"]["queues"][0], "full")
                self.assertEqual(tickets(full["running"]) if field == "running" else full["ceiling"], want)

    def test_collect_runs_no_sysctl(self):
        calls = []

        def refuse(argv, *args, **kwargs):
            calls.append(argv)
            raise FileNotFoundError(2, "not run in a test", argv[0])

        with patch("codeteam2.deck.collect.subprocess.run", side_effect=refuse):
            self.snapshot()
        self.assertEqual([argv for argv in calls if "sysctl" in str(argv)], [])

    def test_the_deck_never_writes_under_run(self):
        put_job(self.queue, "r1", job("r1", state="running", started=NOW - 60, pid=4242, cost=1.0,
                                      env={"K": "v"}))
        put_job(self.queue, "q1", job("q1", submitted=NOW - 30))
        put_job(self.queue, "d1", job("d1", state="done", submitted=NOW - 900, started=NOW - 600,
                                      finished=NOW - 500))
        (self.queue / "half.json").write_text('{"ticket": "t2", "sta')
        (self.queue / ".runner.lock").write_text("")
        write_runner(self.run / "queue-runner.json")
        before = self.record_run()
        cache = self.c.Cache()
        first = self.snapshot(cache=cache)
        self.snapshot(now=NOW + 5, cache=cache)
        self.assertEqual(tickets(queue_class(first["builds"]["queues"][0], "full")["running"]), ["r1"])
        self.assertEqual(self.record_run(), before)

    def test_the_queue_view_and_the_runner_state_are_recomputed_every_5_seconds(self):
        runner = self.run / "queue-runner.json"
        write_runner(runner, used=1.0, budget=6)
        put_job(self.queue, "q1", job("q1", submitted=NOW - 60))
        cache = self.c.Cache()
        first = self.snapshot(now=NOW, cache=cache)["builds"]["queues"][0]
        self.assertEqual(tickets(queue_class(first, "full")["queued"]), ["q1"])
        put_job(self.queue, "q2", job("q2", submitted=NOW - 30))
        write_runner(runner, used=4.0, budget=8, beat=NOW + 2)
        held = self.snapshot(now=NOW + 2, cache=cache)["builds"]["queues"][0]
        self.assertEqual(tickets(queue_class(held, "full")["queued"]), ["q1"])
        self.assertEqual((held["runner"]["used"], held["runner"]["budget"]), (1.0, 6))
        due = self.snapshot(now=NOW + 5, cache=cache)["builds"]["queues"][0]
        self.assertEqual(tickets(queue_class(due, "full")["queued"]), ["q1", "q2"])
        self.assertEqual((due["runner"]["used"], due["runner"]["budget"]), (4.0, 8))


class IntegrationTests(CollectEndToEndCase):
    """collect() end to end over a fixture tree: tessa is a codeteam2 team, bramble is still on v1."""

    def test_the_snapshot(self):
        json.dumps(self.snap)
        tessa = self._team("tessa")
        lane = self._session(tessa, "Coord-a")
        kinds = {a["kind"] for a in self.snap["alerts"]}
        rows = [
            ("the codeteam2 team is up", tessa["state"], "up"),
            ("with its sessions", sorted(s["name"] for s in tessa["sessions"]), ["Coord-a", "Orc-Tessa"]),
            ("the lane is blocked, for 300 s, and held",
             (lane["flags"]["blocked"], lane["flags"]["blocked_for_s"], lane["flags"]["held"]), (True, 300, True)),
            ("the alerts carry blocked and held", {"blocked", "held"} <= kinds, True),
            ("and no heartbeat alert", "heartbeat" in kinds, False),
            ("a team whose v2 folder does not exist is v1", self._team("bramble")["state"], "v1"),
            ("with no sessions", self._team("bramble")["sessions"], []),
            ("and gets no v2 folder created", (self.bramble_home / "v2").exists(), False),
        ]
        for name, got, want in rows:
            with self.subTest(name):
                assert_same(self, got, want)


def silent_lane_snapshot(collect, root, wt, ps_text=""):
    herdr = ReadOnlyHerdr(agents=[{"pane_id": "p-a", "name": "tessa-a", "agent_status": "working"}],
                          panes=[{"pane_id": "p-a", "label": "tessa-a"}])
    return collect.collect(now=NOW, herdr=herdr, ps_text=ps_text,
                           **silent_lane_fixture(root, wt))


def lane_agent(snap):
    return snap["teams"][0]["sessions"][0]["agents"][0]


class SilentAgentTests(CollectReaderCase):
    """A silent subagent is stalled unless a build tool runs in its worktree; when ps did not answer it is not
    stalled (no process list says it has no build), and the snapshot's errors name ps."""

    def test_collect_flags_a_silent_agent(self):
        wt = self.root / "wt-a"
        rows = [
            ("named only by a tail or less process it is stalled",
             f"  PID ELAPSED ARGS\n 3001 13:00 tail -f {wt}/log\n 3002 13:00 less {wt}/x\n", True),
            ("when ps fails it is not stalled and the errors name ps", None, False),
        ]
        for i, (name, ps_text, stalled) in enumerate(rows):
            root = self.root / f"row-{i}"
            ps_fails = patch("codeteam2.deck.collect.subprocess.run", side_effect=FileNotFoundError(2, "no ps", "ps"))
            with self.subTest(name), ps_fails if ps_text is None else contextlib.nullcontext():
                snap = silent_lane_snapshot(self.c, root, wt, ps_text)
                self.assertIs(lane_agent(snap)["flags"]["stalled"], stalled)
                if ps_text is None:
                    self.assertTrue(any(e.startswith("ps") for e in snap["errors"]), snap["errors"])
