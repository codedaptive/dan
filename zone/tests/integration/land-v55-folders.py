#!/opt/homebrew/bin/python3 -u
"""The opt-in v5.5 folder command contract."""
import contextlib
import fcntl
import importlib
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

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tests" / "integration"))
from quiet_seed import quiet_seed

setup = importlib.import_module("land-v55-setup")

ROOT = Path(__file__).resolve().parents[3]
cl = setup.load_entry("cl_v55_folders")
import codeteam_jj as jj


def git(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True).stdout.strip()


def build_seed(repo: Path) -> None:
    repo.mkdir()
    with patch.dict(os.environ, {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}):
        git(repo, "init", "-q", "-b", "main")
        quiet_seed(repo)
        for name in ("app/a.txt", "lib/l.txt", "extras/a.txt", "extras/b.txt", "README.md"):
            path = repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(name + "\n")
        git(repo, "add", ".")
        git(repo, "-c", "user.name=fixture", "-c", "user.email=fixture@local", "commit", "-qm", "initial")
        git(repo, "branch", "integration")
        git(repo, "branch", "landing")


# Copy only the standalone repository, before hooks or worktrees exist.
SEED = tempfile.TemporaryDirectory(prefix="land-v55-folders-seed-", dir=ROOT)
SEED_REPO = Path(SEED.name) / "repo"
build_seed(SEED_REPO)


@contextlib.contextmanager
def fixture(v55=True, land_extra='', lane_owns='["app", "extras/*.txt", "missing-*.txt"]'):
    with tempfile.TemporaryDirectory(prefix="case-", dir=SEED.name) as tmp:
        root = Path(tmp).resolve()
        repo = root / "repo"
        shutil.copytree(SEED_REPO, repo)
        home = root / "home"
        home.mkdir()
        manifest = root / "sample.toml"
        manifest.write_text(f'repo = "{repo}"\nworktree_root = "{root / "team"}"\n'
                            f'[land]\nv55 = {str(v55).lower()}\nseed_index = false\n'
                            f'{land_extra}\n[[lanes]]\nname = "app"\npath = "app"\n'
                            f'owns = {lane_owns}\ndeps = ["lib"]\n'
                            '[[lanes]]\nname = "lib"\npath = "lib"\n')
        with patch.dict(os.environ, {"HOME": str(home), "GIT_CONFIG_NOSYSTEM": "1",
                                     "GIT_CONFIG_GLOBAL": str(home / "gitconfig"),
                                     "CODETEAM_QUEUE_DIR": str(root / "build-queue")}):
            team = cl.Team(manifest)
            team.notify = Mock()
            calls = []

            run = subprocess.run

            def git_only(argv, **kwargs):
                # file_list reads the revision's tree with git; every ccwuji folder op is faked below.
                assert argv[0] == jj.GIT, argv
                return run(argv, **kwargs)

            def made(folder):
                # The folder op makes the folder, never its parent.
                if not Path(folder).parent.is_dir():
                    raise jj.JjError(f"cannot make {folder}: its parent is missing")
                Path(folder).mkdir()

            def setup_repo(repo, **kwargs):
                calls.append(("setup_repo", repo))
                return True

            def add_zone_folder(repo, folder, name, zone, paths, **kwargs):
                calls.append(("add_zone_folder", folder, name, zone, paths))
                made(folder)

            def add_request_folder(repo, zone_folder, folder, name, zone, paths, **kwargs):
                calls.append(("add_request_folder", folder, name, zone, paths))
                made(folder)

            def remove_folder(cwd, name, **kwargs):
                # The folder and its git worktree go; a missing folder has no worktree.
                calls.append(("remove_folder", name))
                wo = name.removeprefix("rwt-")
                for line in git(team.repo, "worktree", "list", "--porcelain").splitlines():
                    tree = line.removeprefix("worktree ")
                    if line.startswith("worktree ") and tree.endswith(f"/{wo}") and Path(tree).is_dir():
                        git(team.repo, "worktree", "remove", "--force", tree)

            seam = {"setup_repo": setup_repo, "add_zone_folder": add_zone_folder,
                    "add_request_folder": add_request_folder, "remove_folder": remove_folder}
            with patch.object(jj, "history", lambda: "ccwuji"), \
                    patch.object(jj, "subprocess", SimpleNamespace(run=git_only, DEVNULL=subprocess.DEVNULL)), \
                    patch.multiple(jj, **seam), patch.object(cl, "spawn"):
                yield team, calls


def cut(team, wo="w", zone="app", paths=None, staff_as_orc=False, goal="g", done="d"):
    cl.cmd_wo_cut(team, SimpleNamespace(zone=zone, wo=wo, paths=paths, staff_as_orc=staff_as_orc,
                                       with_=None, goal=goal, done=done))


def refuse(call):
    with pytest.raises(SystemExit) as exc:
        call()
    assert exc.value.code != 0


def folder_record(team, wo="w", folder_exists=True, workspace=True):
    tree = team.root / "wo" / "app" / wo
    if folder_exists:
        tree.parent.mkdir(parents=True, exist_ok=True)
        git(team.repo, "worktree", "add", "-q", "--detach", str(tree), "main")
    rec = {"wo": wo, "zone": "app", "tree": str(tree), "v55": True}
    if workspace:
        rec["workspace"] = f"rwt-{wo}"
    team.save_wo(rec)
    return rec


def remove(team, force=False):
    cl.cmd_folder_remove(team, SimpleNamespace(wo="w", force=force, drop=False, reason=None))


@pytest.mark.parametrize("goal, done, missing, retired", [
    pytest.param(None, "d", "--goal", None, id="missing-goal"),
    pytest.param("g", None, "--done", None, id="missing-done"),
    pytest.param("", "d", "--goal", None, id="empty-goal"),
    pytest.param("g", "", "--done", None, id="empty-done"),
    pytest.param("  ", "d", "--goal", None, id="blank-goal"),
    pytest.param("g", "  ", "--done", None, id="blank-done"),
    pytest.param(None, "d", "--goal", {"goal": "old goal"}, id="retired-goal-only"),
    pytest.param("g", None, "--done", {"done": "old done"}, id="retired-done-only"),
])
def test_cut_goal_done_refusals(goal, done, missing, retired, capsys):
    with fixture() as (team, calls):
        if retired is not None:
            team.save_wo({"wo": "w", "zone": "app", **retired})
            team.wo_file("w").rename(team.wo_file("w").with_suffix(".retired.json"))
        exit_code = None
        try:
            cut(team, goal=goal, done=done)
        except SystemExit as exc:
            exit_code = exc.code
        assert exit_code is not None and exit_code != 0
        assert missing in capsys.readouterr().err
        assert not (team.root / "wo" / "app" / "w").exists()
        assert not team.wo_file("w").exists()


@pytest.mark.parametrize("prior", ["none", "retired", "live"])
def test_cut_goal_done_record(prior):
    goal, done = "  Build the feature\nwith care  ", "  Tests pass\nand record persists  "
    with fixture() as (team, calls):
        if prior != "none":
            team.save_wo({"wo": "w", "zone": "app", "goal": goal, "done": done, "joined": "earlier"})
            if prior == "retired":
                team.wo_file("w").rename(team.wo_file("w").with_suffix(".retired.json"))
        cut(team, goal=goal if prior == "none" else None, done=done if prior == "none" else None)
        assert (team.root / "wo" / "app" / "w").is_dir()
        record = json.loads(team.wo_file("w").read_text())
        assert (record.get("goal"), record.get("done")) == (goal, done)


@pytest.mark.parametrize("zone", ["app", "lib"], ids=["same-zone", "cross-zone"])
def test_cut_goal_done_live_record_existing_folder(zone, capsys):
    with fixture() as (team, calls):
        team.save_wo({"wo": "w", "zone": "app", "goal": "g", "done": "d", "joined": "earlier"})
        original = team.wo_file("w").read_bytes()
        tree = team.root / "wo" / "app" / "w"
        tree.mkdir(parents=True)
        error = None
        try:
            cut(team, zone=zone, goal=None, done=None)
        except (SystemExit, FileExistsError) as exc:
            error = exc
        assert isinstance(error, SystemExit) and error.code != 0
        assert "work order w exists" in capsys.readouterr().err
        assert team.wo_file("w").read_bytes() == original


@pytest.mark.parametrize("failure", [jj.JjError, OSError], ids=["jj-error", "os-error"])
def test_cut_goal_done_live_record_add_failure(failure):
    with fixture() as (team, calls):
        team.save_wo({"wo": "w", "zone": "app", "goal": "g", "done": "d", "joined": "earlier"})
        original = team.wo_file("w").read_bytes()
        error = None
        with patch.object(jj, "add_request_folder", side_effect=failure("fixture failure")):
            try:
                cut(team, goal=None, done=None)
            except (SystemExit, OSError) as exc:
                error = exc
        assert isinstance(error, OSError) or isinstance(error, SystemExit) and error.code != 0
        assert not (team.root / "wo" / "app" / "w").exists()
        assert team.wo_file("w").exists()
        assert team.wo_file("w").read_bytes() == original


def test_v55_off_uses_git_worktree_without_jj():
    with fixture(v55=False) as (team, calls):
        cut(team)
        tree = team.root / "wo" / "app" / "w"
        assert git(team.repo, "rev-parse", "refs/heads/wo/app/w") == git(team.repo, "rev-parse", "integration")
        assert str(tree) in git(team.repo, "worktree", "list", "--porcelain")
        assert calls == []


def test_zone_bookmark_is_created_at_base():
    with fixture() as (team, calls):
        cut(team)
        result = subprocess.run(["git", "rev-parse", "--verify", "refs/heads/zone/app"], cwd=team.repo,
                                capture_output=True, text=True)
        assert result.returncode == 0
        assert result.stdout.strip() == git(team.repo, "rev-parse", "main")


def test_request_record_has_folder_fields_and_no_git_branch():
    with fixture() as (team, calls):
        cut(team)
        rec = team.wo("w")
        tree = team.root / "wo" / "app" / "w"
        assert {k: rec[k] for k in ("wo", "zone", "tree", "workspace", "zone_folder", "bookmark", "paths", "v55")} == {
            "wo": "w", "zone": "app", "tree": str(tree), "workspace": "rwt-w",
            "zone_folder": str(team.root / "zwt" / "app"), "bookmark": "zone/app",
            "paths": ["app", "extras/a.txt", "extras/b.txt", "lib"], "v55": True}
        assert rec["cut"]
        assert rec["base"] == git(team.repo, "rev-parse", "zone/app")
        assert "branch" not in rec
        assert subprocess.run(["git", "show-ref", "--verify", "--quiet", "refs/heads/wo/app/w"], cwd=team.repo).returncode != 0
        assert str(tree) not in git(team.repo, "worktree", "list", "--porcelain")


def test_wo_cut_prints_only_the_request_path(capsys):
    with fixture() as (team, calls):
        cut(team)
        assert capsys.readouterr().out == f"{team.root / 'wo' / 'app' / 'w'}\n"


def test_empty_zone_sparse_paths_refuse_with_zone_name(capsys):
    with fixture() as (team, calls):
        team.zones["app"] = ["no-such-*.txt"]
        team.zones["lib"] = ["also-missing-*.txt"]
        refuse(lambda: cut(team))
        assert any(line.startswith("zone app has no paths for its folder") for line in capsys.readouterr().err.splitlines())
        assert not team.wo_file("w").exists()


def test_jj_error_causes_nonzero_exit():
    with fixture() as (team, calls):
        with patch.object(jj, "setup_repo", side_effect=jj.JjError("fixture failure")):
            refuse(lambda: cut(team))
        assert not team.wo_file("w").exists()


def test_staff_cut_uses_orc_full_tree_sparse_path():
    with fixture() as (team, calls):
        cut(team, zone="reviewer", staff_as_orc=True)
        assert team.wo("w")["paths"] == ["."]


@pytest.mark.parametrize("state", ["live", "switch-retired"])
def test_folder_remove_retires_record(state):
    with fixture() as (team, calls):
        rec = folder_record(team)
        if state == "switch-retired":
            rec["retired"] = "2026-11-22 12:00"
            rec["retired_reason"] = ("open at the v5.5 switch (2026-11-22 12:00); "
                                     "its tree is kept and its work is redone in a v5.5 zone folder")
            (team.dir / "wo" / "w.retired.json").write_text(json.dumps(rec))
            team.wo_file("w").unlink()
        remove(team)
        rec = json.loads((team.dir / "wo" / "w.retired.json").read_text())
        assert rec["retired"] and rec["removed_by"] == "folder-remove"
        if state == "switch-retired":
            assert rec["retired"] == "2026-11-22 12:00"
            assert rec["retired_reason"] == ("open at the v5.5 switch (2026-11-22 12:00); "
                                             "its tree is kept and its work is redone in a v5.5 zone folder")
        assert not team.wo_file("w").exists()


@pytest.mark.parametrize("state", ["queued", "untracked", "sparse-change", "first-status-line", "missing", "no-workspace"],
                         ids=["queued", "untracked", "sparse-change", "first-status-line", "missing", "no-workspace"])
def test_folder_remove_refuses_record(state):
    with fixture() as (team, calls):
        if state == "sparse-change":
            rec = sparse_record(team)
        else:
            rec = folder_record(team, folder_exists=state != "missing", workspace=state != "no-workspace")
        if state == "queued":
            (team.dir / "queue" / "001.json").write_text(json.dumps({"wo": "other", "wos": ["other", "w"]}))
        elif state == "untracked":
            (Path(rec["tree"]) / "untracked").write_text("work")
        elif state in ("sparse-change", "first-status-line"):
            if state == "first-status-line":
                # The porcelain line " M app/a.txt" starts with a space; it must be read unstripped.
                rec["paths"] = ["app"]
                team.save_wo(rec)
            (Path(rec["tree"]) / "app" / "a.txt").write_text("work\n")
        refuse(lambda: remove(team))
        assert calls == [] and team.wo_file("w").exists()


def sparse_record(team):
    """A request folder holding only app/: git sees every file outside the sparse set as deleted."""
    rec = folder_record(team)
    rec["paths"] = ["app"]
    team.save_wo(rec)
    for name in ("lib/l.txt", "extras/a.txt", "extras/b.txt", "README.md"):
        (Path(rec["tree"]) / name).unlink()
    return rec


def test_folder_remove_ignores_files_outside_the_sparse_paths():
    with fixture() as (team, calls):
        sparse_record(team)
        remove(team)
        assert not team.wo_file("w").exists()


def test_folder_remove_force_accepts_folder():
    with fixture() as (team, calls):
        folder_record(team, folder_exists=False)
        remove(team, force=True)
        assert not team.wo_file("w").exists()
        assert json.loads((team.dir / "wo" / "w.retired.json").read_text())["removed_by"] == "folder-remove"


def test_folder_remove_refuses_when_v55_is_off():
    with fixture(v55=False) as (team, calls):
        folder_record(team)
        refuse(lambda: remove(team))
        assert calls == []


def test_wo_retire_refuses_workspace_record_and_names_folder_remove(capsys):
    with fixture() as (team, calls):
        folder_record(team, folder_exists=False)
        refuse(lambda: cl.cmd_wo_retire(team, SimpleNamespace(wo="w", force=True, reason=None)))
        assert "w is a v5.5 request folder: remove it with folder-remove" in capsys.readouterr().err.splitlines()
        assert team.wo_file("w").exists() and calls == []


@pytest.mark.parametrize("with_member", [False, True])
def test_land_refuses_workspace_record_including_with_member(with_member, capsys):
    with fixture() as (team, calls):
        folder_record(team, folder_exists=False)
        if with_member:
            team.save_wo({"wo": "other", "zone": "app", "tree": str(team.repo), "branch": "other"})
        args = SimpleNamespace(wo="other" if with_member else "w", with_=["w"] if with_member else [], untested=False)
        with patch.object(cl, "check_work_order", side_effect=AssertionError("work started")):
            refuse(lambda: cl.cmd_land(team, args))
        assert "w is a v5.5 request folder: land checks and queues git work order trees only" in capsys.readouterr().err.splitlines()
        assert team.wo_file("w").exists() and calls == []


def test_land_one_refuses_workspace_record_before_landing(capsys):
    with fixture() as (team, calls):
        folder_record(team, folder_exists=False)
        (team.dir / "queue" / "001.json").write_text(json.dumps({"wo": "w", "wos": ["w"]}))
        with patch.object(cl, "land_entry", side_effect=AssertionError("work started")), patch.object(cl, "prune_queue"):
            refuse(lambda: cl.cmd_land_one(team, SimpleNamespace(wo="w")))
        assert "w is a v5.5 request folder: land-one lands git work order trees only" in capsys.readouterr().err.splitlines()
        assert team.wo_file("w").exists() and calls == []


def test_wo_pull_refuses_workspace_record_before_git(capsys):
    with fixture() as (team, calls):
        rec = folder_record(team, folder_exists=False)
        with patch.object(cl, "git", side_effect=AssertionError("work started")):
            refuse(lambda: cl.wo_pull(team, rec))
        assert "w is a v5.5 request folder: wo-pull merges into git work order trees only" in capsys.readouterr().err.splitlines()
        assert calls == []


def test_zone_folder_add_holds_the_folder_lock_with_the_bookmark_made():
    with fixture() as (team, calls):
        seen = []

        def probe():
            with open(team.repo / ".git" / jj.LOCK_NAME, "a") as other:
                try:
                    fcntl.flock(other.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                    return "free"
                except BlockingIOError:
                    return "held"

        add_zone_folder = jj.add_zone_folder

        def add(repo, folder, *args, **kwargs):
            branch = subprocess.run(["git", "rev-parse", "-q", "--verify", "refs/heads/zone/app"], cwd=team.repo)
            seen.append(("add", probe(), branch.returncode))
            return add_zone_folder(repo, folder, *args, **kwargs)

        real_git = cl.git

        def git_probe(cwd, *args, **kw):
            if args[:1] == ("branch",) and args[1] == "zone/app":
                seen.append(("branch", probe()))
            return real_git(cwd, *args, **kw)

        with patch.object(jj, "add_zone_folder", add), patch.object(cl, "git", git_probe):
            cut(team)
        assert seen == [("branch", "held"), ("add", "held", 0)]


def test_request_folder_add_that_made_nothing_leaves_no_record():
    with fixture() as (team, calls):
        with patch.object(jj, "add_request_folder", side_effect=jj.JjError("fixture failure")):
            refuse(lambda: cut(team))
        assert not (team.root / "wo" / "app" / "w").exists()
        assert not team.wo_file("w").exists()


def test_request_folder_add_that_made_the_folder_keeps_its_record():
    with fixture() as (team, calls):
        tree = team.root / "wo" / "app" / "w"

        def add(repo, zone_folder, folder, *args, **kwargs):
            folder.mkdir()
            raise jj.JjError("fixture failure")

        with patch.object(jj, "add_request_folder", add):
            refuse(lambda: cut(team))
        assert tree.is_dir()
        assert team.wo("w")["workspace"] == "rwt-w"


def test_wo_cut_git_uses_git_even_when_v55_is_enabled():
    with fixture() as (team, calls):
        tree = cl.wo_cut_git(team, "app", "w")
        assert Path(tree) == team.root / "wo" / "app" / "w"
        assert git(team.repo, "rev-parse", "refs/heads/wo/app/w") == git(team.repo, "rev-parse", "integration")
        assert str(tree) in git(team.repo, "worktree", "list", "--porcelain")
        assert calls == []


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
