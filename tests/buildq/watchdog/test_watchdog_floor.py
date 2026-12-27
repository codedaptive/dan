# codechi:test zit
"""Unit tests for the watchdog's disk floor and the teams it reads: the landing clones, the manifests, and the teams
whose runners run another checkout."""

import contextlib
import io
import json
import plistlib
from pathlib import Path
from unittest.mock import patch

import pytest
from dan.buildq.watchdog import busy_land_clones as busy_module
from dan.buildq.watchdog import check_teams as teams_module
from dan.buildq.watchdog import sweep_disk as floor
from dan.buildq.watchdog.constants import STALE_S
from dan.buildq.watchdog.free_gb import free_gb
from dan.buildq.watchdog.land_clones import land_clones
from dan.buildq.watchdog.manifests import manifests
from dan.buildq.watchdog.runs_from import runs_from
from dan.model.jobs import OLD_PREFIX as OLD_LABEL_PREFIX
from dan.model.jobs import PREFIX as LABEL_PREFIX


class TestFloor:
    @pytest.fixture(autouse=True)
    def setup(self, ports, tmp_path):
        self.ports = ports
        self.tmp = tmp_path
        self.busy, self.floor, self.teams = busy_module, floor, teams_module

    def test_free_gb(self):
        for name, path, gib, expected in (("specified", Path("/scratch"), 100.0, 107.3741824),
                                          ("home", None, 100.0, 107.3741824)):
            with patch.object(self.ports.rules, "free_gib", return_value=gib) as helper, \
                    patch("os.statvfs", side_effect=AssertionError("statvfs fallback")):
                assert free_gb(self.ports, path) == expected
                helper.assert_called_once_with(path if path is not None else self.ports.home, proc=self.ports.proc)

    def test_manifests_take_the_placed_copy_first(self):
        for index in range(8):
            tmp = self.tmp
            root = Path(tmp) / str(index)
            teams, devlop = root / "teams", root / "devlop"
            placed = devlop / "team-jj/team/manifest/jj.toml"
            design = devlop / "team-jj/design/jj/teams/jj.toml"
            production = teams / "jj.toml"
            rows = (
                ("placed only", [placed], [root / "devlop/team-jj/team/manifest/jj.toml"]),
                ("design only", [design, teams / "a.toml"],
                 [root / "teams/a.toml", root / "devlop/team-jj/design/jj/teams/jj.toml"]),
                ("teams only", [production], [root / "teams/jj.toml"]),
                ("teams beats design", [production, design], [root / "teams/jj.toml"]),
                ("placed beats design", [placed, design], [root / "devlop/team-jj/team/manifest/jj.toml"]),
                ("placed beats teams", [placed, production], [root / "devlop/team-jj/team/manifest/jj.toml"]),
                ("unmarked placed", [placed, devlop / "team-down/team/manifest/down.toml", teams / "down.toml"],
                 [root / "devlop/team-jj/team/manifest/jj.toml", root / "devlop/team-down/team/manifest/down.toml"]),
                ("unmarked design", [devlop / "team-down/design/down/teams/down.toml"],
                 [root / "devlop/team-down/design/down/teams/down.toml"]),
            )
            name, files, expected = rows[index]
            self.ports.files.ensure_folder(teams)
            up = devlop / "team-jj/team/v2/up"
            self.ports.files.ensure_folder(up.parent)
            self.ports.files.append(up, b"")
            files += [devlop / "team-jj/design/jj/teams/aimodel.toml"]
            for path in files:
                self.ports.files.ensure_folder(path.parent)
                self.ports.files.write_atomic(path, "")
            actual = manifests(self.ports, teams, devlop)
            if len(expected) > 1:
                actual, expected = sorted(actual), sorted(expected)
            assert actual == expected

    def test_land_clones_follow_the_validation_tier(self):
        root = Path("/t")
        itest = {"itest": root / "land" / "itest"}
        rows = {"no-land-table": ({}, {}),
                "land-enabled-local-validate": ({"enabled": True}, {**itest, "validate": root / "land" / "validate"}),
                "alphallm-validates-elsewhere": ({"alphallm": {"host": "alphaLLM", "path": "~/x"}}, itest),
                "local-validate-path": ({"validate": {"local": True, "path": "/v"}}, {**itest, "validate": Path("/v")}),
                "validate-on-another-host": ({"validate": {"host": "box", "path": "/v"}}, itest)}
        for name, (land, clones) in rows.items():
            assert land_clones(self.ports, {'land': land} if land else {}, root) == clones

    def test_busy_land_clones_are_the_live_stage_5_and_6_runs_by_manifest(self):
        tmp = self.tmp
        stages = Path(tmp)
        rows = {"1": {"stage": "Stage 6", "name": "validation at abc", "pid": 111},
                "2": {"stage": "Stage 5", "name": "recheck of w at M 1", "pid": 222},     # dead
                "3": {"stage": "Stage 2", "name": "check of w", "pid": 333},              # not a clone of its own
                "4": {"stage": "Stage 5", "name": "recheck of v at M 2", "pid": 444}}     # command unreadable
        for name, row in rows.items():
            self.ports.files.write_atomic(stages / f"{name}.json", json.dumps(row))
        self.ports.files.write_atomic(stages / "5.json", "{")
        commands = {111: "python3 /x/codeteam-land /m/teams/t.toml validate-run\n", 444: None}
        with patch.object(self.ports.proc, "pid_alive", side_effect=lambda pid: pid != 222):
            busy = busy_module.busy_land_clones(self.ports, stages, command=commands.get)
        assert busy == {('/m/teams/t.toml', 'validate'), ('*', 'itest')}

    def test_busy_land_clone_with_other_users_process(self):
        tmp = self.tmp
        stages = Path(tmp)
        self.ports.files.write_atomic(stages / "1.json", json.dumps({"stage": "Stage 6", "pid": 111}))
        commands = {111: "python3 /x/codeteam-land /m/teams/t.toml validate-run"}
        with patch.object(self.ports.proc, "pid_alive", return_value=True):
            busy = busy_module.busy_land_clones(self.ports, stages, command=commands.get)
        assert busy == {('/m/teams/t.toml', 'validate')}

    def test_an_idle_land_clone_loses_its_build_output_only_below_the_red_line_and_never_while_held(self):
        # Each row: free GB, whether the idle itest clone's target goes, and the token logged (None: nothing printed).
        for name, free, removed, logged in (("above-land-floor", 100.0, False, None),
                                             ("below-one-third", 20.0, True, "removed")):
            tmp = self.tmp
            base = Path(tmp) / name
            teams, q, root = base / "teams", base / "queue", base / "team-t"
            self.ports.files.ensure_folder(teams)
            self.ports.files.ensure_folder(q)
            manifest = teams / "t.toml"
            self.ports.files.write_atomic(manifest, f'worktree_root = "{root}"\n[land]\nenabled = true\n')
            for kind in ("itest", "validate"):
                self.ports.files.ensure_folder(root / "land" / kind / "target" / "debug")
            stages = base / "restart" / "stages"
            self.ports.files.ensure_folder(stages)
            self.ports.files.write_atomic(stages / "9-0.json", json.dumps({"stage": "Stage 6", "name": "validation at abc", "pid": 9}))
            ran = {9: f"python3 codeteam-land {manifest} validate-run"}
            calls, out = [], io.StringIO()
            with (patch.object(self.floor, "last_active", return_value=0.0),
                  patch.object(self.ports.proc, "pid_alive", side_effect=lambda pid: pid in ran),
                  patch.object(self.busy, "ps_command", side_effect=lambda p, pid, **kw: ran.get(pid)),
                  patch.object(self.ports.proc, "run", side_effect=lambda argv, **kw: calls.append(argv)),
                  patch.object(self.ports.proc, "spawn_detached", side_effect=lambda argv, **kw: calls.append(argv)),
                  contextlib.redirect_stdout(out)):
                lines = floor.sweep_disk(self.ports, teams, q, min_gb=150, idle_s=1800, free=lambda: free,
                                                 land_min_gb=53.7, devlop=base / "none")
            assert not ([argv for argv in calls if any("herdr" in str(a) or "codeteam2" in str(a) for a in argv)])
            if logged is None:
                assert out.getvalue().strip() == ''
            else:
                assert logged in out.getvalue()
            assert all((line in out.getvalue() for line in lines))
            assert self.ports.files.exists(root / 'land' / 'itest' / 'target') == (not removed)
            assert (self.ports.files.exists(root / 'land' / 'validate' / 'target') and self.ports.files.info(root / 'land' / 'validate' / 'target').is_dir)
            assert (self.ports.files.exists(root / 'land' / 'itest') and self.ports.files.info(root / 'land' / 'itest').is_dir)


    def test_runs_from_reads_the_land_job(self):
        tmp = self.tmp
        agents, other, newer = Path(tmp) / "agents", Path(tmp) / "jj", Path(tmp) / "newer"
        self.ports.files.ensure_folder(agents)
        rows = {
            "old-only": ({OLD_LABEL_PREFIX: other}, (other, other / "teams" / "t.toml")),
            "new-only": ({LABEL_PREFIX: newer}, (newer, newer / "teams" / "t.toml")),
            "home-paths": ({LABEL_PREFIX: Path("~/other")},
                           (Path(tmp) / "other", Path(tmp) / "other/teams/t.toml")),
            "both": ({OLD_LABEL_PREFIX: other, LABEL_PREFIX: newer}, (newer, newer / "teams" / "t.toml")),
            "no-land-job": ({}, None),
            "unreadable-plist": ({LABEL_PREFIX: None}, None),
            "new-unreadable-old-read": ({LABEL_PREFIX: None, OLD_LABEL_PREFIX: other}, (other, other / "teams" / "t.toml")),
            "this-checkouts-own-tool": ({LABEL_PREFIX: self.ports.root}, None),
        }
        for name, (jobs, found) in rows.items():
            folder = agents / name
            self.ports.files.ensure_folder(folder)
            for prefix, checkout in jobs.items():
                path = Path(folder) / f"{prefix}.codeteam-land.t.plist"
                if checkout is None:
                    self.ports.files.write_atomic(path, "not a plist")
                else:
                    args = ["/py", str(checkout / "bin" / "codeteam-land"),
                            str(checkout / "teams" / "t.toml"), "queue-run"]
                    self.ports.files.write_atomic(path, plistlib.dumps({"ProgramArguments": args}))
            assert runs_from(self.ports, 't', Path(folder)) == found

    def _dead_loop_team(self):
        base = Path(self.tmp)
        root = base / "team-t"
        self.ports.files.ensure_folder(root / "team" / "v2")
        self.ports.files.append(root / "team" / "v2" / "up", b"")
        self.ports.files.ensure_folder(base / "teams")
        prod = base / "teams" / "t.toml"
        self.ports.files.write_atomic(prod, f'worktree_root = "{root}"\n')
        return root, prod

    @pytest.mark.parametrize("other_checkout", [False, True])
    def test_a_dead_loop_starts_with_the_checkout_its_runners_run(self, other_checkout):
        root, prod = self._dead_loop_team()
        other = Path(self.tmp) / "jj"
        self.ports.files.ensure_folder(other / "teams")
        theirs = other / "teams" / "t.toml"
        self.ports.files.write_atomic(theirs, f'worktree_root = "{root}"\n')
        elsewhere = (other, theirs) if other_checkout else None
        want = ([str(other / "v2" / "bin" / "codeteam2"), "ensure-loop", str(theirs)] if other_checkout
                else [str(self.ports.root / "v2" / "bin" / "codeteam2"), "ensure-loop", str(prod)])
        ran = []
        with (patch.object(self.teams, "manifests", return_value=[prod]),
              patch.object(self.teams, "runs_from", return_value=elsewhere),
              patch.object(self.ports.panes, "notify") as notify,
              patch.object(self.ports.proc, "run", side_effect=lambda argv, **kw: ran.append(argv)),
              contextlib.redirect_stdout(io.StringIO())):
            teams_module.check_teams(self.ports)
        notify.assert_any_call("codeteam watchdog: t", "loop heartbeat missing", detached=True)
        assert ran == [want]

    @pytest.mark.parametrize("stale,loaded,plist", [(False, True, False), (True, True, False), (False, False, True)],
                             ids=["missing-loaded", "stale-loaded", "missing-plist-unloaded"])
    def test_a_dead_loop_is_not_restarted_beside_a_loaded_minute_agent(self, stale, loaded, plist):
        root, prod = self._dead_loop_team()
        if stale:
            self.ports.files.write_atomic(root / "team" / "v2" / "heartbeat", "")
            self.ports.clock.sleep(STALE_S + 60)
        if loaded:
            self.ports.launchd.loaded["com.codeteam.dan.t.minute"] = object()
        if plist:
            agent = self.ports.home / "Library" / "LaunchAgents" / "com.codeteam.dan.t.minute.plist"
            self.ports.files.ensure_folder(agent.parent)
            self.ports.files.write_atomic(agent, "installed")
        ran = []
        with (patch.object(self.teams, "manifests", return_value=[prod]),
              patch.object(self.teams, "runs_from", return_value=None),
              patch.object(self.ports.panes, "notify") as notify,
              patch.object(self.ports.proc, "run", side_effect=lambda argv, **kw: ran.append(argv)),
              contextlib.redirect_stdout(io.StringIO())):
            teams_module.check_teams(self.ports)
        notify.assert_called_once()
        title, message = notify.call_args.args
        assert title == "codeteam watchdog: t"
        if stale:
            assert message.startswith("loop heartbeat ") and message.endswith(" min old")
        else:
            assert message == "loop heartbeat missing"
        assert ran == ([] if loaded else [[str(self.ports.root / "v2" / "bin" / "codeteam2"),
                                          "ensure-loop", str(prod)]])

    def test_the_floor_leaves_another_checkouts_clones_and_queued_trees(self):
        tmp = self.tmp
        base = Path(tmp)
        teams, q, root, other = base / "teams", base / "queue", base / "team-t", base / "jj"
        self.ports.files.ensure_folder(teams)
        self.ports.files.ensure_folder(q)
        self.ports.files.write_atomic(teams / "t.toml", f'worktree_root = "{root}"\n[land]\nenabled = true\n')
        self.ports.files.ensure_folder(root / "land" / "itest" / "target")
        for wo in ("busy", "idle"):
            self.ports.files.ensure_folder(root / "wo" / "A" / wo / "target")
            self.ports.files.write_atomic(root / "wo" / "A" / wo / ".git", "gitdir: x\n")
        self.ports.files.ensure_folder(other / "run" / "queue")
        self.ports.files.write_atomic(other / "run" / "queue" / "1.json", json.dumps({"state": "running",
                                                                    "worktree": str(root / "wo" / "A" / "busy")}))
        with (patch.object(self.floor, "runs_from", return_value=(other, other / "teams" / "t.toml")),
              patch.object(self.floor, "last_active", return_value=0.0),
              patch.object(self.ports.proc, "spawn_detached"),
              contextlib.redirect_stdout(io.StringIO())):
            done = floor.sweep_disk(self.ports, teams, q, min_gb=150, idle_s=1800, free=lambda: 20.0,
                                            land_min_gb=53.7, devlop=base / "none")
        assert len(done) == 1, done
        assert str(root / 'wo' / 'A' / 'idle' / 'target') in done[0]
        assert (self.ports.files.exists(root / 'wo' / 'A' / 'busy' / 'target') and self.ports.files.info(root / 'wo' / 'A' / 'busy' / 'target').is_dir), "a build in the other checkout's queue"
        assert (self.ports.files.exists(root / 'land' / 'itest' / 'target') and self.ports.files.info(root / 'land' / 'itest' / 'target').is_dir), "the other checkout's landing clone"
