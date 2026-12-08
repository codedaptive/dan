"""Fold resolved jj conflicts without changing the tip tree or unrelated history."""
from contextlib import contextmanager
import importlib
import json
import os
from pathlib import Path
import subprocess
from types import SimpleNamespace

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_fold_real")
JJ = "/opt/homebrew/bin/jj"
pytestmark = [
    pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration", reason="zone integration only"),
    pytest.mark.skipif(not Path(JJ).is_file(), reason="jj is not installed"),
]


@pytest.mark.parametrize("case,code", [
    pytest.param("zone-fold", 0, id="zone-fold-three-conflicts"),
    pytest.param("request-fold", 0, id="request-fold-preserves-zone"),
    pytest.param("zone-conflicted-tip", 2, id="zone-conflicted-tip"),
    pytest.param("request-conflicted-tip", 2, id="request-conflicted-tip"),
    pytest.param("zone-marker", 2, id="zone-marker-tip"),
    pytest.param("request-marker", 2, id="request-marker-tip"),
    pytest.param("nothing", 5, id="nothing-to-fold"),
    pytest.param("open-folder", 3, id="open-request-folder"),
])
def test_cmd_fold(tmp_path, monkeypatch, capsys, case, code):
    for key in list(os.environ):
        if key.startswith(("GIT_", "JJ_", "CODETEAM_", "HERDR_")):
            monkeypatch.delenv(key)
    home = tmp_path / "home"
    home.mkdir()
    for key, value in {"HOME": home, "XDG_CONFIG_HOME": home / "config", "GIT_CONFIG_NOSYSTEM": "1",
                       "GIT_CONFIG_GLOBAL": home / "gitconfig", "CODETEAM_QUEUE_DIR": tmp_path / "queue"}.items():
        monkeypatch.setenv(key, str(value))
    repo = tmp_path / "repo"
    repo.mkdir()
    for args in (("init", "-q", "-b", "main"), ("config", "user.name", "Fixture"),
                 ("config", "user.email", "fixture@local"), ("config", "commit.gpgSign", "false")):
        setup.git(repo, *args)
    (repo / "web").mkdir()
    (repo / "web/a.txt").write_text("seed\n")
    for args in (("add", "."), ("commit", "-qm", "seed"), ("branch", "integration"), ("branch", "landing")):
        setup.git(repo, *args)
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(tmp_path / "team"))}\n'
                        '[land]\nv55 = true\nseed_index = false\n'
                        '[[lanes]]\nname = "web"\npath = "web"\nowns = ["web"]\n')
    team = cl.Team(manifest)
    cfg = cl.jj_config(team)
    cl.ensure_jj_repo(team, cfg)
    zone, _ = cl.ensure_zone_folder(team, "web", cfg)

    def jj(*args, cwd=repo):
        return subprocess.run([JJ, "--no-pager", *args], cwd=cwd, env=dict(os.environ, JJ_CONFIG=str(cfg)),
                              check=True, capture_output=True, text=True).stdout.strip()

    (zone / "web/zone.txt").write_text("zone\n")
    jj("describe", "-m", "zone work", cwd=zone)
    jj("bookmark", "set", "zone/web", "-r", "@", cwd=zone)
    request_case = case.startswith("request-")
    if request_case:
        request = team.root / "wo/web/wo-1"
        request.parent.mkdir(parents=True)
        cl.codeteam_jj.add_request_folder(team.repo, zone, request, "rwt-wo-1", "zone/web", ["web"], config=cfg)
        work = request
    else:
        work = zone
    if case != "nothing":
        (work / "web/a.txt").write_text("work\n")
        jj("describe", "-m", "first", cwd=work)
        first = jj("log", "--no-graph", "-r", "@", "-T", "change_id", cwd=work)
        for n in (1, 2):
            jj("new", "-m", f"work {n}", cwd=work)
            (work / f"web/extra{n}.txt").write_text(f"{n}\n")
        if not request_case:
            jj("bookmark", "set", "zone/web", "-r", "@", cwd=zone)
            jj("new", "main", "-m", "base change")
            (repo / "web/a.txt").write_text("base\n")
            jj("bookmark", "set", "main", "-r", "@")
            jj("rebase", "-s", first, "-d", "main", cwd=zone)
        else:
            jj("new", "zone/web", "-m", "zone advance", cwd=zone)
            (zone / "web/a.txt").write_text("base\n")
            jj("bookmark", "set", "zone/web", "-r", "@", cwd=zone)
            jj("rebase", "-s", first, "-d", "zone/web", cwd=request)
        jj("new", "-m", "tip", cwd=work)
        if "conflicted-tip" not in case:
            (work / "web/a.txt").write_text("resolved\n")
        if "marker" in case:
            marker = work / "web/.jjconflict-base-0/a.txt"
            marker.parent.mkdir()
            marker.write_text("unresolved\n")
        if not request_case:
            jj("bookmark", "set", "zone/web", "-r", "@", cwd=zone)
    boundary = jj("log", "--no-graph", "-r", "zone/web", "-T", "commit_id", cwd=zone)
    if request_case:
        jj("new", "-m", "working copy", cwd=request)
        team.save_wo({"wo": "wo-1", "zone": "web", "tree": str(request), "workspace": "rwt-wo-1",
                      "bookmark": "zone/web", "zone_boundary": boundary})
    if case == "open-folder":
        request = team.root / "wo/web/wo-1"
        request.parent.mkdir(parents=True)
        cl.codeteam_jj.add_request_folder(team.repo, zone, request, "rwt-wo-1", "zone/web", ["web"], config=cfg)
        team.save_wo({"wo": "wo-1", "zone": "web", "tree": str(request), "workspace": "rwt-wo-1",
                      "bookmark": "zone/web", "zone_boundary": boundary})
    tip_rev = "@-" if request_case else "zone/web"
    span = f"{boundary}..@-" if request_case else "main..zone/web"
    tip = jj("log", "--no-graph", "-r", tip_rev, "-T", "commit_id", cwd=work)
    before = jj("log", "--no-graph", "-r", span, "-T", 'commit_id ++ "\\n"', cwd=work)
    zone_before = jj("log", "--no-graph", "-r", "::zone/web", "-T", 'commit_id ++ "\\n"', cwd=zone)
    conflicts = jj("log", "--no-graph", "-r", f"conflicts() & ({span})", "-T", 'commit_id ++ "\\n"', cwd=work).splitlines()
    if case == "nothing":
        assert conflicts == []
    else:
        assert len(conflicts) == (4 if "conflicted-tip" in case else 3)
        assert (tip in conflicts) == ("conflicted-tip" in case)
    events = []
    def spy_lock(real, name):
        @contextmanager
        def wrapped(owner, zone):
            with real(owner, zone):
                events.append((name, "enter", zone))
                yield
            events.append((name, "exit", zone))
        return wrapped

    real_jj = cl.codeteam_jj._jj
    def spy_jj(args, *rest):
        if args[0] == "squash":
            events.append(("squash",))
        return real_jj(args, *rest)

    monkeypatch.setattr(cl.codeteam_jj, "zit_lock", spy_lock(cl.codeteam_jj.zit_lock, "zit"))
    monkeypatch.setattr(cl, "landing_hold_lock", spy_lock(cl.landing_hold_lock, "hold"))
    monkeypatch.setattr(cl.codeteam_jj, "_jj", spy_jj)
    capsys.readouterr()
    try:
        result = cl.cmd_fold(team, SimpleNamespace(zone="web", wo="wo-1" if request_case else None))
    except SystemExit as exc:
        result = exc.code
    assert result in (None, 0) if code == 0 else result == code
    err = capsys.readouterr().err
    if code == 0:
        assert events == [
            ("zit", "enter", "zone/web"), ("hold", "enter", "web"), ("squash",),
            ("hold", "exit", "web"), ("zit", "exit", "zone/web"),
        ]
        assert jj("log", "--no-graph", "-r", f"conflicts() & ({span})", "-T", "commit_id", cwd=work) == ""
        assert jj("diff", "--from", tip, "--to", tip_rev, cwd=work) == ""
        if request_case:
            assert jj("log", "--no-graph", "-r", "::zone/web", "-T", 'commit_id ++ "\\n"', cwd=zone) == zone_before
        else:
            assert jj("log", "--no-graph", "-r", "@ & (zone/web | children(zone/web))", "-T", "commit_id", cwd=zone)
    else:
        assert jj("log", "--no-graph", "-r", span, "-T", 'commit_id ++ "\\n"', cwd=work) == before
        assert jj("log", "--no-graph", "-r", tip_rev, "-T", "commit_id", cwd=work) == tip
        assert jj("log", "--no-graph", "-r", "::zone/web", "-T", 'commit_id ++ "\\n"', cwd=zone) == zone_before
        if "conflicted-tip" in case:
            assert "web/a.txt" in err
        if "marker" in case:
            assert "web/.jjconflict-base-0/a.txt" in err
        if case == "open-folder":
            assert "rwt-wo-1" in err
