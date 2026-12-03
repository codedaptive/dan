"""Moving a zone with a closed or active real jj request workspace."""

import os
from pathlib import Path
import shutil
import subprocess

import pytest

import codeteam_jj as layer


pytestmark = [
    pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
                       reason="integration group only"),
    pytest.mark.skipif(not Path(layer.JJ).is_file(), reason="jj is not installed"),
]


@pytest.fixture
def scene(jj_sandbox, scene_seed, tmp_path, monkeypatch, request):
    """Return (repo, config, zone, folder, jj, published) for one row: scene_seed's repo copied into jj_sandbox's
    tmp_path/repo and its origin.git to tmp_path/origin.git, origin's url pointed at that copy, then set up for jj with
    bookmark zone/a, its zone folder holding "zone work", and the request folder active-request holding "request work"
    at request-tip (joined into zone/a for the "named-clean", "named-clean-conflicting" and "unnamed" rows). main then
    moves to a new commit "published work", whose id is `published` (for "named-clean-conflicting" it also writes
    "published side" to zone/widget.py, so the zone's work conflicts on it), and the repo's working copy is a new
    change on it."""
    monkeypatch.delenv("CODETEAM_MANIFEST", raising=False)
    monkeypatch.setenv("GIT_TERMINAL_PROMPT", "0")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / layer.CONFIG_HOME))
    config = tmp_path / "jj.toml"
    layer.write_config(config, user_name="Test", user_email="test@example.invalid", base_bookmark="main")
    repo = jj_sandbox

    def run(argv, cwd=repo):
        result = subprocess.run(argv, cwd=cwd, capture_output=True, text=True,
                                stdin=subprocess.DEVNULL)
        assert result.returncode == 0, f"{argv!r}: {result.stdout}\n{result.stderr}"
        return result.stdout.strip()

    def jj(*args, cwd=repo):
        return run([layer.JJ, "--no-pager", "--config", 'ui.editor="false"', *args], cwd)

    shutil.copytree(scene_seed / "repo", repo, symlinks=True, dirs_exist_ok=True)
    shutil.copytree(scene_seed / "origin.git", tmp_path / "origin.git", symlinks=True)
    # The remote url is the one absolute path the seed holds.
    run(["git", "remote", "set-url", "origin", str(tmp_path / "origin.git")])
    layer.setup_repo(repo, config=config, base="main")
    jj("bookmark", "create", "zone/a", "-r", "main")
    zone = tmp_path / "zone-folder"
    layer.add_zone_folder(repo, zone, "zone-folder", "zone/a", ["zone"], config=config)
    (zone / "zone" / "widget.py").write_text("zone work\n")
    jj("describe", "-m", "zone work", cwd=zone)
    jj("bookmark", "set", "zone/a", "-r", "@", cwd=zone)
    folder = tmp_path / "active-request"
    layer.add_request_folder(repo, zone, folder, "active-request", "zone/a", ["zone"], config=config)
    (folder / "zone" / "requested.py").write_text("request work\n")
    jj("describe", "-m", "request work", cwd=folder)
    jj("bookmark", "set", "request-tip", "-r", "@", cwd=folder)
    # "unnamed" is joined and clean too, so only the name keeps it blocking.
    if request.param in ("named-clean", "named-clean-conflicting", "unnamed"):
        assert layer.join(repo, folder, "request-tip", "zone/a", config=config).status == "joined"
    jj("new", "main", "-m", "published work")
    (repo / "base.txt").write_text("published\n")
    if request.param == "named-clean-conflicting":
        (repo / "zone").mkdir(exist_ok=True)
        (repo / "zone" / "widget.py").write_text("published side\n")
    jj("bookmark", "set", "main", "-r", "@")
    published = jj("log", "--no-graph", "-r", "main", "-T", "commit_id")
    jj("new", "main")
    return repo, config, zone, folder, jj, published


@pytest.mark.parametrize("scene,closed,status,conflicting", [
    pytest.param("named-clean", {"zone/a": {"active-request"}}, "moved", False, id="named-clean"),
    pytest.param("named-clean-conflicting", {"zone/a": {"active-request"}}, "moved", True,
                 id="named-clean-conflicting"),
    pytest.param("unnamed", {"zone/a": set()}, "requests", False, id="unnamed"),
    pytest.param("named-dirty", {"zone/a": {"active-request"}}, "requests", False, id="named-dirty"),
], indirect=["scene"])
def test_move_zones_closed_real(scene, closed, status, conflicting):
    repo, config, zone, folder, jj, published = scene
    zone_tip = jj("log", "--no-graph", "-r", "zone/a", "-T", "commit_id", cwd=zone)
    zone_working = jj("log", "--no-graph", "-r", "@", "-T", "commit_id", cwd=zone)
    request_tip = jj("log", "--no-graph", "-r", "@", "-T", "commit_id", cwd=folder)
    result = layer.move_zones(repo, "main", {"zone/a": zone}, config=config, closed=closed)["zone/a"]
    assert result.status == status
    if status == "moved":
        assert result.error is None
        assert jj("log", "--no-graph", "-r", f"{published} & ::zone/a", "-T", "commit_id", cwd=zone) == published
    if conflicting:
        # Every commit of the zone's moved work (zone/a and the zone folder's working copy) that jj marks conflicted
        # after the move, the zone work's among them, names widget.py.
        conflicted = jj("log", "--no-graph", "--reversed", "-r",
                        f"conflicts() & {published}..(zone/a | zone-folder@)", "-T",
                        'commit_id ++ "\\n"', cwd=zone).split()
        zone_work = jj("log", "--no-graph", "-r", f'description(substring:"zone work") & {published}::', "-T",
                       "commit_id", cwd=zone)
        assert zone_work in conflicted
        assert result.conflicts == {commit: ("zone/widget.py",) for commit in conflicted}
    elif status == "moved":
        assert result.conflicts == {}
        assert (zone / "zone" / "widget.py").read_text() == "zone work\n"
    else:
        assert result.error is None
        assert result.conflicts == {}
        assert jj("log", "--no-graph", "-r", "zone/a", "-T", "commit_id", cwd=zone) == zone_tip
        assert jj("log", "--no-graph", "-r", "@", "-T", "commit_id", cwd=zone) == zone_working
        assert jj("log", "--no-graph", "-r", "@", "-T", "commit_id", cwd=folder) == request_tip
        assert (folder / "zone" / "requested.py").read_text() == "request work\n"
        assert (folder / "zone" / "widget.py").read_text() == "zone work\n"
