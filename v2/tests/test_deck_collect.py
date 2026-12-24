# codechi:test rit
"""Tests for collect() (collect/snapshot.py) end to end over fixture folders: the build queue in the snapshot, the
team rows, and a silent subagent's stalled flag. Every path is a tempdir fixture, herdr is a fake and ps is text: no
live team, no herdr, no git, no network. Each reader has its own test file (test_deck_<reader>.py).
"""
from loop_support import deck_inputs
import contextlib
import json
import os
from dan.model.errors import ProcessError
from dan.paths.old_stored_names import OLD_STORED
import threading
from concurrent.futures import ThreadPoolExecutor, wait
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from dan.testing.deck import NOW, RUNNER_KEYS, ReadOnlyHerdr, job, queue_class
from deck_support import (
    QUEUE_TOML, CollectEndToEndCase, CollectReaderCase, QueueReadCase, assert_same, lane_agent, put_file,
    put_job, quiet_disk_free, silent_lane_fixture, silent_lane_snapshot, tickets, write_manifest, write_runner
)

# A ps listing in which the build queue's runner (pid 111) is alive.
PS_RUNNER = "  111 00:10 codeteam-buildq\n"


@pytest.mark.parametrize("source", ["list", "environment", "discovery", "list-conf", "environment-conf"])
def test_collect_multiple_queues(tmp_path, monkeypatch, source):
    from dan.deck.collect.snapshot import collect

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
        monkeypatch.setattr("dan.deck.collect.snapshot.CT_HOME", tmp_path / "home")
        put_job(tmp_path / "home" / "run" / "queue", "home-ticket", job("home-ticket", submitted=NOW - 45))
    if source == "list-conf":
        kwargs["queue_conf"] = override
    elif source == "environment-conf":
        monkeypatch.setenv("CODETEAM_QUEUE_CONF", str(override))
    with patch("loop_support.volume_reading", return_value=100.0):
        snap = collect(deck_inputs(), teams_dir=teams, now=NOW, herdr=ReadOnlyHerdr([], []), ps_text=PS_RUNNER,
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
    snapshot, CCDAN_QUEUE_DIR and CCDAN_QUEUE_CONF, and the deck writing nothing under run/."""

    def setUp(self):
        super().setUp()
        from dan.deck.collect import snapshot as collect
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
        return self.c.collect(deck_inputs(), teams_dir=self.teams, now=now, herdr=self.herdr, ps_text=PS_RUNNER,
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
            ("an empty CODETEAM_QUEUE_DIR means unset and the run queue is read", {"CODETEAM_QUEUE_DIR": ""}, False,
             None, {"run/queue/run-job.json": job("run-job", state="running", started=NOW - 60, pid=111)},
             "running", ["run-job"]),
            ("an explicit queue_dir beats CODETEAM_QUEUE_DIR", {"CODETEAM_QUEUE_DIR": "other/queue"}, True, None,
             {"other/queue/other-job.json": job("other-job", state="running", started=NOW - 60, pid=111),
              "run/queue/mine.json": job("mine", state="running", started=NOW - 60, pid=111)},
             "running", ["mine"]),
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
            with self.subTest(name), patch("dan.deck.collect.snapshot.CT_HOME", root), \
                    patch.dict(os.environ, {k: v and str(root / v) for k, v in env.items()}):
                snap = self.c.collect(deck_inputs(), teams_dir=self.teams, now=NOW, herdr=self.herdr, ps_text=PS_RUNNER,
                                      metrics_dir=self.metrics, projects_dir=self.projects,
                                      state_dir=self.root / "empty-state", **kwargs)
                full = queue_class(snap["builds"]["queues"][0], "full")
                self.assertEqual(tickets(full["running"]) if field == "running" else full["ceiling"], want)

    def test_collect_volume_free_space_once_per_pass(self):
        for name in ("alpha", "beta"):
            write_manifest(self.teams / f"{name}.toml", name, self.root / f"team-{name}", self.root / name)
        for free, expected in ((123.456, 123.46), (None, None)):
            with self.subTest(free=free):
                with patch("loop_support.volume_reading", return_value=free) as disk_free:
                    snap = self.snapshot()
                disk_free.assert_called_once_with(Path.home())
                self.assertGreaterEqual(len(snap["teams"]), 2)
                self.assertEqual(snap["volume"]["free_gb"], expected)
                for team in snap["teams"]:
                    self.assertNotIn("free_gb", team)
                    self.assertNotIn("disk", team)
                self.assertNotIn("disk_at", snap)
                self.assertNotIn("largest", snap["builds"])

    def test_collect_runs_no_sysctl(self):
        calls = []

        def refuse(argv, *args, **kwargs):
            calls.append(argv)
            raise FileNotFoundError(2, "not run in a test", argv[0])

        with patch("dan.testing.scheduler.machine.proc.run", side_effect=refuse):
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


@pytest.mark.parametrize("row", ["volume", "herdr", "inflight"])
def test_collect_blocked_sources(tmp_path, request, row):
    from dan.deck.collect.snapshot import Cache, collect

    release = threading.Event()
    request.addfinalizer(release.set)
    calls, futures = [], []

    def volume(*args):
        calls.append("volume")
        release.wait()

    def herdr(*args):
        calls.append(args)
        release.wait()

    class RecordingPool(ThreadPoolExecutor):
        def submit(self, *args, **kwargs):
            future = super().submit(*args, **kwargs)
            futures.append(future)
            return future

    folders = silent_lane_fixture(tmp_path, tmp_path / "wt-a")
    cache = Cache()
    with patch("loop_support.volume_reading", side_effect=volume), \
            patch("dan.deck.collect.snapshot.VOLUME_WAIT_S", 0), \
            patch("dan.deck.collect._v2_team.HERDR_WAIT_S", 0), \
            patch("dan.deck.collect.snapshot.ThreadPoolExecutor", RecordingPool):
        snap = collect(deck_inputs(), now=NOW, herdr=SimpleNamespace(panes=lambda: herdr("pane", "list"), agents=lambda: herdr("agent", "list")), ps_text="", cache=cache, **folders)
        if row == "inflight":
            collect(deck_inputs(), now=NOW, herdr=SimpleNamespace(panes=lambda: herdr("pane", "list"), agents=lambda: herdr("agent", "list")), ps_text="", cache=cache, **folders)
        release.set()
        wait(futures)

    if row == "volume":
        assert snap["volume"]["free_gb"] is None
        assert "volume: no answer in 0 s" in snap["errors"]
    elif row == "herdr":
        assert f"herdr {OLD_STORED.session}: no answer in 0 s" in snap["errors"]
    else:
        assert (calls.count("volume"), calls.count(("pane", "list")), calls.count(("agent", "list"))) == (1, 1, 1)


class SilentAgentTests(CollectReaderCase):
    """A silent subagent is stalled unless a build tool runs in its worktree; when ps did not answer it is not
    stalled (no process list says it has no build), and the snapshot's errors name ps."""

    def test_collect_ps_timeout(self):
        from dan.deck.collect.snapshot import PS_TIMEOUT_S

        release = threading.Event()
        self.addCleanup(release.set)
        rows = [
            ("ps outlives its timeout", False, "ps:"),
            ("ps never returns", True, "ps: no answer"),
        ]
        for i, (name, hangs, error) in enumerate(rows):
            with self.subTest(name):
                timeouts = []

                def refuse(argv, *args, **kwargs):
                    if argv == ["ps", "-axo", "pid,etime,args"]:
                        timeout = kwargs.get("timeout")
                        timeouts.append(timeout)
                        if hangs:
                            release.wait()
                        raise ProcessError("ps timed out", timeout=timeout)
                    raise FileNotFoundError(2, "not run in a test", argv[0])

                wait = patch("dan.deck.collect.snapshot.PS_WAIT_S", 0) if hangs else contextlib.nullcontext()
                with patch("dan.testing.scheduler.machine.proc.run", side_effect=refuse), wait:
                    snap = silent_lane_snapshot(self.c, self.root / f"timeout-{i}", self.root / "wt-a", None)
                if not hangs:
                    self.assertEqual(timeouts, [PS_TIMEOUT_S])
                self.assertTrue(any(e.startswith(error) for e in snap["errors"]), snap["errors"])

    def test_collect_flags_a_silent_agent(self):
        wt = self.root / "wt-a"
        rows = [
            ("named only by a tail or less process it is stalled",
             f"  PID ELAPSED ARGS\n 3001 13:00 tail -f {wt}/log\n 3002 13:00 less {wt}/x\n", True),
            ("when ps fails it is not stalled and the errors name ps", None, False),
        ]
        for i, (name, ps_text, stalled) in enumerate(rows):
            root = self.root / f"row-{i}"
            ps_fails = patch("dan.testing.scheduler.machine.proc.run", side_effect=FileNotFoundError(2, "no ps", "ps"))
            with self.subTest(name), ps_fails if ps_text is None else contextlib.nullcontext():
                snap = silent_lane_snapshot(self.c, root, wt, ps_text)
                self.assertIs(lane_agent(snap)["flags"]["stalled"], stalled)
                if ps_text is None:
                    self.assertTrue(any(e.startswith("ps") for e in snap["errors"]), snap["errors"])
