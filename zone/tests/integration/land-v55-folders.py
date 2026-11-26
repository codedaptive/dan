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
import tomllib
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

JJ = "/opt/homebrew/bin/jj"
NO_EDITOR = ("--config", 'ui.editor="false"')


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


# Copy only the standalone repository, before jj state, hooks or worktrees exist.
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

            def fake(argv, *, cwd, env, capture_output, text, stdin):
                calls.append((list(argv), cwd, env["JJ_CONFIG"], Path(env["JJ_CONFIG"]).is_file()))
                if argv[3:] == ["git", "init", "--colocate"]:
                    (Path(cwd) / ".jj").mkdir()
                if argv[3:5] == ["workspace", "add"]:
                    # Real jj 0.47.1 makes the workspace folder but not its parent: "Cannot access <folder>", exit 1.
                    if not Path(argv[5]).parent.is_dir():
                        return SimpleNamespace(returncode=1, stdout="", stderr=f"Error: Cannot access {argv[5]}")
                    (Path(argv[5]) / ".jj").mkdir(parents=True)
                if argv[3:5] == ["workspace", "remove"]:
                    # Real jj deletes the workspace's folder and its git worktree; a missing folder has no worktree.
                    wo = argv[5].removeprefix("rwt-")
                    for line in git(team.repo, "worktree", "list", "--porcelain").splitlines():
                        tree = line.removeprefix("worktree ")
                        if line.startswith("worktree ") and tree.endswith(f"/{wo}") and Path(tree).is_dir():
                            git(team.repo, "worktree", "remove", "--force", tree)
                if argv[3:7] == ["--ignore-working-copy", "log", "--no-graph", "-r"] and argv[8:] == ["-T", "commit_id"]:
                    # A request's <workspace>@ is on the commit it was cut from, as after a real cut.
                    rev = "zone/app" if argv[7].endswith("@") else argv[7]
                    return SimpleNamespace(returncode=0, stdout=git(team.repo, "rev-parse", rev), stderr="")
                if argv[3:7] == ["--ignore-working-copy", "file", "list", "-r"]:
                    # Real jj lists the revision's tree.
                    return SimpleNamespace(returncode=0, stdout=git(team.repo, "ls-tree", "-r", "--name-only", argv[7])
                                           + "\n", stderr="")
                return SimpleNamespace(returncode=0, stdout="jj 0.47.1\n" if argv[3:] == ["--version"] else "", stderr="")

            with patch.object(jj, "subprocess", SimpleNamespace(run=fake, DEVNULL=subprocess.DEVNULL)), \
                    patch.object(cl, "spawn"):
                yield team, calls


def cut(team, wo="w", zone="app", paths=None, staff_as_orc=False):
    cl.cmd_wo_cut(team, SimpleNamespace(zone=zone, wo=wo, paths=paths, staff_as_orc=staff_as_orc))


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
    cl.cmd_folder_remove(team, SimpleNamespace(wo="w", force=force))


def test_v55_off_uses_git_worktree_without_jj_or_config():
    with fixture(v55=False) as (team, calls):
        cut(team)
        tree = team.root / "wo" / "app" / "w"
        assert git(team.repo, "rev-parse", "refs/heads/wo/app/w") == git(team.repo, "rev-parse", "integration")
        assert str(tree) in git(team.repo, "worktree", "list", "--porcelain")
        assert calls == []
        assert not (team.dir / "jj-config.toml").exists()


def test_config_exists_before_each_jj_call_and_is_selected():
    with fixture() as (team, calls):
        cut(team)
        assert cl.codeteam_jj is jj
        assert calls
        assert all(config == str(team.dir / "jj-config.toml") and existed for _, _, config, existed in calls)


def test_config_uses_git_identity_and_auto_track():
    with fixture(land_extra='jj_auto_track = ["*.py", "docs/**"]') as (team, calls):
        git(team.repo, "config", "user.name", "Example Author")
        git(team.repo, "config", "user.email", "author@example.test")
        assert cl.jj_config(team) == team.dir / "jj-config.toml"
        config = tomllib.loads((team.dir / "jj-config.toml").read_text())
        assert config["user"] == {"name": "Example Author", "email": "author@example.test"}
        assert config["snapshot"]["auto-track"] == '(glob:"*.py" | glob:"docs/**") ~ root-glob:".test-record*"'


def test_repository_setup_runs_again_when_jj_state_is_gone_though_marked():
    with fixture() as (team, calls):
        cut(team, "first")
        assert (team.dir / "jj-setup.json").is_file()
        shutil.rmtree(team.repo / ".jj")
        calls.clear()
        cut(team, "second")
        argvs = [row[0] for row in calls]
        assert [JJ, *NO_EDITOR, "git", "init", "--colocate"] in argvs
        assert [JJ, *NO_EDITOR, "bookmark", "track", "main@origin"] in argvs


def test_repository_setup_runs_once():
    with fixture() as (team, calls):
        cut(team, "first")
        setup = [[JJ, *NO_EDITOR, "--version"], [JJ, *NO_EDITOR, "git", "init", "--colocate"],
                 [JJ, *NO_EDITOR, "bookmark", "track", "main@origin"]]
        assert [row[0] for row in calls[:3]] == setup
        assert (team.dir / "jj-setup.json").is_file()
        calls.clear()
        cut(team, "second")
        assert not any(row[0][3:] in (["git", "init", "--colocate"],
                                       ["bookmark", "track", "main@origin"]) for row in calls)
        assert not any(row[0][3:5] == ["workspace", "add"] and row[0][5] == str(team.root / "zwt" / "app")
                       for row in calls)


def test_zone_bookmark_is_created_at_base():
    with fixture() as (team, calls):
        cut(team)
        result = subprocess.run(["git", "rev-parse", "--verify", "refs/heads/zone/app"], cwd=team.repo,
                                capture_output=True, text=True)
        assert result.returncode == 0
        assert result.stdout.strip() == git(team.repo, "rev-parse", "main")


def test_zone_folder_sparse_paths_include_deps_roots_and_expanded_globs():
    with fixture(land_extra='root_files = ["README.md", "lib", "extras/*.txt"]') as (team, calls):
        cut(team)
        zone = team.root / "zwt" / "app"
        commands = [(argv, cwd) for argv, cwd, _, _ in calls]
        assert ([JJ, *NO_EDITOR, "workspace", "add", str(zone), "--name", "zwt-app", "-r", "zone/app",
                 "--sparse-patterns", "empty"], str(team.repo)) in commands
        assert ([JJ, *NO_EDITOR, "sparse", "set", "--add", "app", "--add", "extras/a.txt", "--add",
                 "extras/b.txt", "--add", "lib", "--add", "README.md"], str(zone)) in commands


def test_request_folder_uses_explicit_paths_and_zone_folder_as_cwd():
    with fixture() as (team, calls):
        cut(team, paths=["app/a.txt", "README.md"])
        zone, tree = team.root / "zwt" / "app", team.root / "wo" / "app" / "w"
        commands = [(argv, cwd) for argv, cwd, _, _ in calls]
        assert ([JJ, *NO_EDITOR, "workspace", "add", str(tree), "--name", "rwt-w", "-r", "zone/app",
                 "--sparse-patterns", "empty"], str(zone)) in commands
        assert ([JJ, *NO_EDITOR, "sparse", "set", "--add", "app/a.txt", "--add", "README.md", "--add", "lib"],
                str(tree)) in commands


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
        assert any(argv[3:5] == ["workspace", "add"] for argv, _, _, _ in calls)


def test_empty_zone_sparse_paths_refuse_with_zone_name(capsys):
    with fixture() as (team, calls):
        team.zones["app"] = ["no-such-*.txt"]
        team.zones["lib"] = ["also-missing-*.txt"]
        refuse(lambda: cut(team))
        assert "zone app has no paths for its folder: its owns, deps and root_files match nothing" in capsys.readouterr().err.splitlines()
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
        assert ([JJ, *NO_EDITOR, "sparse", "set", "--add", "."], str(team.root / "zwt" / "orc")) in [
            (argv, cwd) for argv, cwd, _, _ in calls]


@pytest.mark.parametrize("state", ["live", "switch-retired"])
def test_folder_remove_calls_jj_from_repo_and_retires_record(state):
    with fixture() as (team, calls):
        rec = folder_record(team)
        if state == "switch-retired":
            rec["retired"] = "2026-11-22 12:00"
            rec["retired_reason"] = ("open at the v5.5 switch (2026-11-22 12:00); "
                                     "its tree is kept and its work is redone in a v5.5 zone folder")
            (team.dir / "wo" / "w.retired.json").write_text(json.dumps(rec))
            team.wo_file("w").unlink()
        remove(team)
        assert ([JJ, *NO_EDITOR, "workspace", "remove", "rwt-w"], str(team.repo)) in [
            (argv, cwd) for argv, cwd, _, _ in calls]
        assert all(config == str(team.dir / "jj-config.toml") and existed for _, _, config, existed in calls)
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
    """A request folder holding only app/: git sees every file outside the sparse set as deleted (jj 0.47.1)."""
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
        assert any(argv[3:] == ["workspace", "remove", "rwt-w"] for argv, _, _, _ in calls)
        assert not team.wo_file("w").exists()


@pytest.mark.parametrize("state", ["dirty", "missing"], ids=["dirty", "missing"])
def test_folder_remove_force_accepts_folder(state):
    with fixture() as (team, calls):
        rec = folder_record(team, folder_exists=state != "missing")
        if state == "dirty":
            (Path(rec["tree"]) / "untracked").write_text("work")
        remove(team, force=True)
        assert any(argv[3:] == ["workspace", "remove", "rwt-w"] for argv, _, _, _ in calls)
        assert not team.wo_file("w").exists()
        assert json.loads((team.dir / "wo" / "w.retired.json").read_text())["removed_by"] == "folder-remove"


def test_folder_remove_refuses_when_v55_is_off():
    with fixture(v55=False) as (team, calls):
        folder_record(team)
        refuse(lambda: remove(team))
        assert calls == [] and not (team.dir / "jj-config.toml").exists()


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


def wrap_jj(step):
    """Run step(argv, cwd, inner, kw) in place of the fixture's fake jj runner."""
    inner = jj.subprocess.run
    return patch.object(jj.subprocess, "run", lambda argv, **kw: step(argv, kw["cwd"], inner, kw))


def test_zone_folder_add_holds_the_folder_lock_with_the_bookmark_made():
    with fixture() as (team, calls):
        seen = []

        def probe():
            with open(team.repo / ".jj" / jj.LOCK_NAME, "a") as other:
                try:
                    fcntl.flock(other.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                    return "free"
                except BlockingIOError:
                    return "held"

        def step(argv, cwd, inner, kw):
            if argv[3:5] == ["workspace", "add"] and argv[5] == str(team.root / "zwt" / "app"):
                branch = subprocess.run(["git", "rev-parse", "-q", "--verify", "refs/heads/zone/app"], cwd=team.repo)
                seen.append(("add", probe(), branch.returncode))
            return inner(argv, **kw)

        real_git = cl.git

        def git_probe(cwd, *args, **kw):
            if args[:1] == ("branch",) and args[1] == "zone/app":
                seen.append(("branch", probe()))
            return real_git(cwd, *args, **kw)

        with wrap_jj(step), patch.object(cl, "git", git_probe):
            cut(team)
        assert seen == [("branch", "held"), ("add", "held", 0)]


def test_request_folder_add_that_made_nothing_leaves_no_record():
    with fixture() as (team, calls):
        def step(argv, cwd, inner, kw):
            if argv[3:5] == ["workspace", "add"] and argv[7] == "rwt-w":
                return SimpleNamespace(returncode=1, stdout="", stderr="fixture failure")
            return inner(argv, **kw)

        with wrap_jj(step):
            refuse(lambda: cut(team))
        assert not (team.root / "wo" / "app" / "w").exists()
        assert not team.wo_file("w").exists()


def test_request_folder_add_that_made_the_folder_keeps_its_record():
    with fixture() as (team, calls):
        tree = team.root / "wo" / "app" / "w"

        def step(argv, cwd, inner, kw):
            if argv[3:5] == ["sparse", "set"] and cwd == str(tree):
                return SimpleNamespace(returncode=1, stdout="", stderr="fixture failure")
            return inner(argv, **kw)

        with wrap_jj(step):
            refuse(lambda: cut(team))
        assert tree.is_dir()
        assert team.wo("w")["workspace"] == "rwt-w"


def test_wo_cut_git_uses_git_even_when_v55_is_enabled():
    with fixture() as (team, calls):
        tree = cl.wo_cut_git(team, "app", "w")
        assert Path(tree) == team.root / "wo" / "app" / "w"
        assert git(team.repo, "rev-parse", "refs/heads/wo/app/w") == git(team.repo, "rev-parse", "integration")
        assert str(tree) in git(team.repo, "worktree", "list", "--porcelain")
        assert calls == [] and not (team.dir / "jj-config.toml").exists()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
