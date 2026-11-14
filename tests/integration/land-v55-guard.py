#!/opt/homebrew/bin/python3 -u
"""The opt-in v5.5 guarded-position contract."""
import contextlib
import fcntl
import importlib.machinery
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_v55_guard", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)

INTEGRATION = "refs/heads/integration"
BASE = "refs/heads/main"


def git(repo, *args):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
                          cwd=repo, check=True, capture_output=True, text=True).stdout.strip()


def build_seed(repo: Path) -> tuple[str, str]:
    repo.mkdir()
    with patch.dict(os.environ, {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}):
        git(repo, "init", "-q", "-b", "main")
        git(repo, "commit", "-q", "--allow-empty", "-m", "first")
        first = git(repo, "rev-parse", "HEAD")
        git(repo, "commit", "-q", "--allow-empty", "-m", "second")
        second = git(repo, "rev-parse", "HEAD")
        git(repo, "branch", "integration")
        git(repo, "branch", "landing")
    return first, second


# Position tests copy the same two-commit history, never another test's moved refs.
SEED = tempfile.TemporaryDirectory(prefix="land-v55-guard-seed-", dir=ROOT)
SEED_REPO = Path(SEED.name) / "repo"
FIRST, SECOND = build_seed(SEED_REPO)


@contextlib.contextmanager
def fixture(v55="true", extra_manifest=""):
    with tempfile.TemporaryDirectory(prefix="case-", dir=SEED.name) as tmp:
        root = Path(tmp)
        repo = root / "repo"
        shutil.copytree(SEED_REPO, repo)
        manifest = root / "sample.toml"
        switch = "" if v55 is None else f"v55 = {v55}\n"
        manifest.write_text(f'repo = "{repo}"\nworktree_root = "{root / "team"}"\n'
                            f'{extra_manifest}[land]\norchestrator = "Skippy"\n{switch}')
        with patch.dict(os.environ, {"CODETEAM_QUEUE_DIR": str(root / "build-queue"),
                                     "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}):
            team = cl.Team(manifest)
            team.notify = Mock()
            (team.dir / "queue" / "001-w.json").write_text(
                json.dumps({"wo": "w", "wos": ["w"], "review": "land"}))
            with patch.object(cl, "prune_queue"), patch.object(cl, "spawn"):
                yield team, FIRST, SECOND


def write_positions(team, refs):
    path = team.dir / "v55-positions.json"
    path.write_text(json.dumps({"refs": refs, "time": "fixture", "by": "fixture"}))
    return path


def recorded(team):
    return json.loads((team.dir / "v55-positions.json").read_text())["refs"]


def nonzero_exit(call):
    with pytest.raises(SystemExit) as exc:
        call()
    assert exc.value.code != 0


def test_absent_switch_lands_and_guard_apis_do_not_access_git():
    with fixture(None) as (team, first, second):
        with patch.object(cl, "land_entry", return_value=0) as land:
            assert cl.advance_queue(team) is True
        land.assert_called_once()
        with patch.object(cl, "git", wraps=cl.git) as call_git:
            cl.record_positions(team, {INTEGRATION: first}, "test")
            assert cl.positions_hold(team) is False
        call_git.assert_not_called()
        assert not (team.dir / "v55-positions.json").exists()
        assert not (team.dir / "v55-stopped.json").exists()
        team.notify.assert_not_called()


def test_switch_requires_boolean_true_not_string_or_integer():
    for value in ('"yes"', "1", "false"):
        with fixture(value) as (team, first, second):
            assert team.v55 is False
            with patch.object(cl, "git", wraps=cl.git) as call_git:
                cl.record_positions(team, {BASE: first}, "test")
                assert cl.positions_hold(team) is False
            call_git.assert_not_called()
            assert not (team.dir / "v55-positions.json").exists()


def test_first_advance_records_both_current_refs_and_lands():
    with fixture() as (team, first, second):
        assert team.v55 is True
        with patch.object(cl, "land_entry", return_value=0) as land:
            assert cl.advance_queue(team) is True
        land.assert_called_once()
        record = json.loads((team.dir / "v55-positions.json").read_text())
        assert record["refs"] == {INTEGRATION: second, BASE: second}
        assert "time" in record and "by" in record


def test_sync_integration_records_its_new_position():
    with fixture() as (team, first, second):
        git(team.repo, "update-ref", INTEGRATION, first)
        write_positions(team, {INTEGRATION: first, BASE: second})
        assert cl.sync_integration(team) is True
        assert git(team.repo, "rev-parse", INTEGRATION) == second
        assert recorded(team) == {INTEGRATION: second, BASE: second}


def test_record_positions_keeps_other_recorded_value_after_it_moves():
    with fixture() as (team, first, second):
        write_positions(team, {INTEGRATION: second, BASE: second})
        git(team.repo, "update-ref", BASE, first)
        cl.record_positions(team, {INTEGRATION: first}, "test")
        assert recorded(team) == {INTEGRATION: first, BASE: second}


def test_record_positions_initializes_other_guarded_ref():
    with fixture() as (team, first, second):
        cl.record_positions(team, {INTEGRATION: first}, "test")
        assert recorded(team) == {INTEGRATION: first, BASE: second}


def test_record_positions_ignores_unguarded_refs():
    with fixture() as (team, first, second):
        cl.record_positions(team, {"refs/heads/landing": first}, "test")
        assert not (team.dir / "v55-positions.json").exists()
        path = write_positions(team, {INTEGRATION: second, BASE: second})
        before = path.read_bytes()
        cl.record_positions(team, {"refs/heads/landing": first}, "test")
        assert path.read_bytes() == before


def test_record_positions_reports_write_error_without_raising():
    with fixture() as (team, first, second):
        stderr = io.StringIO()
        with patch.object(Path, "write_text", side_effect=OSError("disk full")), contextlib.redirect_stderr(stderr):
            cl.record_positions(team, {INTEGRATION: first}, "test")
        assert "v55 positions not recorded after test: disk full; the next landing check stops the queue" in stderr.getvalue().splitlines()


def test_move_landing_does_not_change_guarded_record():
    with fixture() as (team, first, second):
        assert team.v55 is True
        path = write_positions(team, {INTEGRATION: second, BASE: second})
        before = path.read_bytes()
        assert cl.move_landing(team, first, second) is True
        assert git(team.repo, "rev-parse", "refs/heads/landing") == first
        assert path.read_bytes() == before


def test_matching_positions_land():
    with fixture() as (team, first, second):
        assert team.v55 is True
        write_positions(team, {INTEGRATION: second, BASE: second})
        with patch.object(cl, "land_entry", return_value=0) as land:
            assert cl.advance_queue(team) is True
        land.assert_called_once()
        team.notify.assert_not_called()


def check_mismatch(ref):
    with fixture() as (team, first, second):
        path = write_positions(team, {INTEGRATION: second, BASE: second})
        before = path.read_bytes()
        git(team.repo, "update-ref", ref, first)
        with patch.object(cl, "land_entry", return_value=0) as land:
            assert cl.advance_queue(team) is False
            assert cl.advance_queue(team) is False
        land.assert_not_called()
        team.notify.assert_called_once()
        to, kind, text = team.notify.call_args.args
        assert (to, kind) == ("Skippy", "REQUEST")
        for value in (INTEGRATION, BASE, first, second):
            assert value in text
        assert f"`codeteam-land {team.manifest} accept-positions`" in text
        assert (team.dir / "v55-stopped.json").exists()
        assert path.read_bytes() == before


def test_integration_mismatch_stops_and_notifies_once():
    check_mismatch(INTEGRATION)


def test_base_mismatch_stops_and_notifies_once():
    check_mismatch(BASE)


def test_restored_position_clears_stop_and_a_new_mismatch_notifies_again():
    with fixture() as (team, first, second):
        write_positions(team, {INTEGRATION: second, BASE: second})
        git(team.repo, "update-ref", INTEGRATION, first)
        with patch.object(cl, "land_entry", return_value=0) as land:
            assert cl.advance_queue(team) is False
            git(team.repo, "update-ref", INTEGRATION, second)
            assert cl.advance_queue(team) is True
            land.assert_called_once()
            assert not (team.dir / "v55-stopped.json").exists()
            git(team.repo, "update-ref", INTEGRATION, first)
            assert cl.advance_queue(team) is False
        assert team.notify.call_count == 2


def test_accept_positions_rewrites_both_refs_clears_stop_and_lands():
    with fixture() as (team, first, second):
        write_positions(team, {INTEGRATION: second, BASE: second})
        git(team.repo, "update-ref", INTEGRATION, first)
        with patch.object(cl, "land_entry", return_value=0) as land:
            assert cl.advance_queue(team) is False
            assert (team.dir / "v55-stopped.json").exists()
            cl.cmd_accept_positions(team, SimpleNamespace())
            assert recorded(team) == {INTEGRATION: first, BASE: second}
            assert not (team.dir / "v55-stopped.json").exists()
            assert cl.advance_queue(team) is True
        land.assert_called_once()


def test_accept_positions_refuses_when_switch_is_off():
    with fixture(None) as (team, first, second):
        nonzero_exit(lambda: cl.cmd_accept_positions(team, SimpleNamespace()))
        assert not (team.dir / "v55-positions.json").exists()


def test_land_one_refuses_mismatch_before_landing():
    with fixture() as (team, first, second):
        write_positions(team, {INTEGRATION: second, BASE: second})
        git(team.repo, "update-ref", INTEGRATION, first)
        with patch.object(cl, "land_entry", return_value=0) as land:
            nonzero_exit(lambda: cl.cmd_land_one(team, SimpleNamespace(wo="w")))
        land.assert_not_called()


def test_queue_run_once_does_not_land_on_mismatch():
    with fixture() as (team, first, second):
        write_positions(team, {INTEGRATION: second, BASE: second})
        git(team.repo, "update-ref", INTEGRATION, first)
        with patch.object(cl, "drive_buildq_restart"), patch.object(cl, "runner_restart", return_value=False), \
                patch.object(cl, "halted", return_value=False), \
                patch.object(cl, "queue_maintenance", return_value=(0, 0)), \
                patch.object(cl, "land_entry", return_value=0) as land:
            cl.cmd_queue_run(team, SimpleNamespace(once=True))
        land.assert_not_called()
        team.notify.assert_called_once()


def child_of(repo, parent):
    """A new commit on top of parent, on no branch: a tip a mover can fast-forward or update a ref to."""
    return git(repo, "commit-tree", f"{parent}^{{tree}}", "-p", parent, "-m", "child")


@pytest.mark.parametrize("bad", [{"refs": ["x"]}, {"time": "fixture"}, ["refs"], "refs"])
def test_wrongly_shaped_record_stops_once_until_accepted(bad):
    with fixture() as (team, first, second):
        (team.dir / "v55-positions.json").write_text(json.dumps(bad))
        with patch.object(cl, "land_entry", return_value=0) as land:
            assert cl.advance_queue(team) is False
            assert cl.advance_queue(team) is False
            land.assert_not_called()
            team.notify.assert_called_once()
            assert (team.dir / "v55-stopped.json").exists()
            cl.cmd_accept_positions(team, SimpleNamespace())
            assert recorded(team) == {INTEGRATION: second, BASE: second}
            assert cl.advance_queue(team) is True
        land.assert_called_once()


@pytest.mark.parametrize("bad", ['{"refs": ["x"]}', '{"time": "fixture"}', '["refs"]', '"refs"', "{not json"])
def test_record_positions_leaves_wrongly_shaped_record_for_the_guard(bad):
    with fixture() as (team, first, second):
        path = team.dir / "v55-positions.json"
        path.write_text(bad)
        cl.record_positions(team, {INTEGRATION: first}, "test")
        assert path.read_text() == bad
        with patch.object(cl, "land_entry", return_value=0) as land:
            assert cl.advance_queue(team) is False
        land.assert_not_called()
        team.notify.assert_called_once()


def test_finish_promotion_records_base_and_integration_at_the_promoted_commit():
    with fixture() as (team, first, second):
        write_positions(team, {INTEGRATION: second, BASE: second})
        promoted = child_of(team.repo, second)
        with patch.object(cl, "promoted_notices"), patch.object(cl, "after_promote"), \
                patch.object(cl, "promotion_stamp"):
            cl.finish_promotion(team, {"C": promoted, "old_integration": second})
        assert git(team.repo, "rev-parse", BASE) == promoted
        assert git(team.repo, "rev-parse", INTEGRATION) == promoted
        assert recorded(team) == {INTEGRATION: promoted, BASE: promoted}


def test_migrate_v54_records_integration_at_base():
    with fixture() as (team, first, second):
        git(team.repo, "commit", "-q", "--allow-empty", "-m", "third")
        third = git(team.repo, "rev-parse", "HEAD")
        write_positions(team, {INTEGRATION: second, BASE: second})
        path = team.dir / "v54-move.json"
        rec = {"old_integration": second, "base": third, "started": "fixture", "done": []}
        path.write_text(json.dumps(rec))
        with patch.object(cl, "cmd_install_hook"), patch.object(cl, "move_backlog"):
            cl.migrate_v54_steps(team, path, rec)
        assert git(team.repo, "rev-parse", INTEGRATION) == third
        assert recorded(team) == {INTEGRATION: third, BASE: second}


def test_migrate_adopt_records_integration_at_exchange_tip():
    with fixture() as (team, first, second):
        write_positions(team, {INTEGRATION: second, BASE: second})
        exchange = child_of(team.repo, second)
        git(team.repo, "branch", "exchange", exchange)
        args = SimpleNamespace(step="adopt", force_unchecked=True, known_failing=None, reason="test")
        with patch.object(cl, "v2_layout", return_value=("exchange", "", {"integration": []}, [])), \
                patch.dict(os.environ, {"CODETEAM_LAND_DRYRUN": "1"}):
            cl.cmd_migrate(team, args)
        assert git(team.repo, "rev-parse", INTEGRATION) == exchange
        assert recorded(team) == {INTEGRATION: exchange, BASE: second}


def test_migrate_adopt_moves_and_records_integration_under_the_land_lock():
    with fixture() as (team, first, second):
        write_positions(team, {INTEGRATION: second, BASE: second})
        exchange = child_of(team.repo, second)
        git(team.repo, "branch", "exchange", exchange)
        args = SimpleNamespace(step="adopt", force_unchecked=True, known_failing=None, reason="test")
        real_record_positions = cl.record_positions
        lock_held = []
        integration_at_record = []

        def observe_record(team, refs, reason):
            with (team.dir / "lock").open("a") as lock_file:
                try:
                    fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    lock_held.append(True)
                else:
                    lock_held.append(False)
                    fcntl.flock(lock_file, fcntl.LOCK_UN)
            integration_at_record.append(git(team.repo, "rev-parse", INTEGRATION))
            return real_record_positions(team, refs, reason)

        with patch.object(cl, "v2_layout", return_value=("exchange", "", {"integration": []}, [])), \
                patch.dict(os.environ, {"CODETEAM_LAND_DRYRUN": "1"}), \
                patch.object(cl, "record_positions", side_effect=observe_record) as record:
            cl.cmd_migrate(team, args)
        record.assert_called_once_with(team, {INTEGRATION: exchange}, "migrate-adopt")
        assert integration_at_record == [exchange]
        assert recorded(team) == {INTEGRATION: exchange, BASE: second}
        assert lock_held == [True]


def test_migrate_adopt_refuses_if_integration_moves_before_update():
    with fixture() as (team, first, second):
        path = write_positions(team, {INTEGRATION: second, BASE: second})
        before = path.read_bytes()
        exchange = child_of(team.repo, second)
        moved = git(team.repo, "commit-tree", f"{second}^{{tree}}", "-p", second, "-m", "mover")
        git(team.repo, "branch", "exchange", exchange)
        common = Path(git(team.repo, "rev-parse", "--path-format=absolute", "--git-common-dir"))
        args = SimpleNamespace(step="adopt", force_unchecked=True, known_failing=None, reason="test")
        real_git = cl.git
        did_move = False

        def move_during_tree_read(cwd, *git_args, **kwargs):
            nonlocal did_move
            if not did_move and any(arg.endswith("^{tree}") for arg in git_args):
                did_move = True
                real_git(team.repo, "update-ref", INTEGRATION, moved)
            return real_git(cwd, *git_args, **kwargs)

        with patch.object(cl, "v2_layout", return_value=("exchange", "", {"integration": []}, [])), \
                patch.dict(os.environ, {"CODETEAM_LAND_DRYRUN": "1"}), \
                patch.object(cl, "git", side_effect=move_during_tree_read):
            with pytest.raises(SystemExit) as exc:
                cl.cmd_migrate(team, args)
        assert exc.value.code != 0
        assert did_move
        assert git(team.repo, "rev-parse", INTEGRATION) == moved
        assert path.read_bytes() == before
        assert not (common / "codeteam-adopt").exists()


def test_lab_move_landing_records_base_at_new_tip():
    with fixture(extra_manifest='mode = "lab"\n') as (team, first, second):
        assert cl.v55_refs(team) == [BASE]
        write_positions(team, {BASE: second})
        tip = child_of(team.repo, second)
        assert cl.move_landing(team, tip, second) is True
        assert git(team.repo, "rev-parse", BASE) == tip
        assert recorded(team) == {BASE: tip}


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
