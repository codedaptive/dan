# codechi:test zit
import os
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.fakes.ccjin import Check, FakeJin
from dan.landing.checks.composition_id import composition_id
from dan.landing.checks.context import tool_check_base
from dan.landing.checks.own_patch_hash import own_patch_hash
from dan.landing.checks.record import append_tool_check
from dan.landing.folders.join import cmd_join
from dan.landing.land_files import SETS_FILE
from dan.landing.shared.records import save_record
from dan.paths.env_prefix import env_prefix
from dan.program.landing import open_landing
from dan.program.wujiflow import workflow


def _git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def _set_row(ports, team, request, side):
    head = _git(request, "rev-parse", "HEAD")
    pins = sorted([f"app:R@{head}", f"web:W@{side}"])
    composed = _git(request, "rev-parse", "HEAD^{tree}")
    own_patch = own_patch_hash(ports, team, request, tool_check_base(ports, team, request))
    web = request.parent.parent / "web/rwt-W"
    web_patch = own_patch_hash(ports, team, web, _git(web, "merge-base", "HEAD", "main"))
    patches = sorted([f"app:R@{own_patch}", f"web:W@{web_patch}"])
    append_tool_check(ports, team, "R", {"set": "pair", "pins": pins, "patches": patches, "own_patch": own_patch,
                                         "composed_tree": composed, "composition": composition_id(patches, composed),
                                         "pin": f"app:R@{head}", "commit": head, "exit": 0,
                                         "mode": "set", "findings": []})


def _set_resolve_case(tmp_path, monkeypatch, jin):
    binary = shutil.which("ccwuji")
    if binary is None:
        pytest.skip("ccwuji is not on PATH")
    for key in tuple(os.environ):
        if key.startswith(("GIT_", "CODETEAM_", env_prefix())):
            monkeypatch.delenv(key)
    for key, value in {
        "GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
        "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.invalid",
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
    }.items():
        monkeypatch.setenv(key, value)
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Test")
    _git(repo, "config", "user.email", "test@example.invalid")
    for lane in ("app", "web"):
        (repo / lane).mkdir()
        (repo / lane / "file").write_text("before\n")
    (repo / "shared.lock").write_text("base\n")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "base")
    tip = _git(repo, "rev-parse", "HEAD")
    _git(tmp_path, "init", "--bare", str(tmp_path / "origin.git"))
    _git(repo, "remote", "add", "origin", str(tmp_path / "origin.git"))
    _git(repo, "push", "origin", "main")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path}"\nbase = "main"\n'
                        f'[land]\nenabled = true\nv55 = true\njin = {jin}\n'
                        '[[lanes]]\nname = "app"\npath = "app"\n'
                        '[[lanes]]\nname = "web"\npath = "web"\n')
    ports = open_landing(Path(__file__).resolve().parents[3] / "bin")
    ports.history = workflow(proc=ports.proc, files=ports.files, clock=ports.clock, binary=binary)
    ports.jin = FakeJin(ports.clock, {"own": Check((), lambda _: True)})
    team = ports.team(manifest)
    wuji = ports.history.wuji
    wuji.initialize(repo, "main", "integration", {"app": ["app"], "web": ["web"]}, root_files=("shared.lock",))
    for lane in ("app", "web"):
        wuji.zone_folder(repo, lane, tmp_path / "zwt" / lane)
    web = tmp_path / "wo/web/rwt-W"
    wuji.request_folder(repo, "web", "rwt-W", web, ("web",))
    (web / "shared.lock").write_text("web\n")
    wuji.save(web, ("shared.lock",), "web work")
    side = _git(web, "rev-parse", "HEAD")
    team.save_wo({"wo": "W", "zone": "web", "workspace": "rwt-W", "bookmark": "zone/web",
                  "tree": str(web), "paths": ["web"]})
    request = tmp_path / "wo/app/rwt-R"
    wuji.request_folder(repo, "app", "rwt-R", request, ("app",), partners=("web/rwt-W",))
    (request / "shared.lock").write_text("app\n")
    (request / "app/file").write_text("app work\n")
    wuji.save(request, ("shared.lock", "app/file"), "app work")
    team.save_wo({"wo": "R", "zone": "app", "workspace": "rwt-R", "bookmark": "zone/app",
                  "tree": str(request), "paths": ["app"], "partners": ["web/W"]})
    save_record(ports, team.dir / SETS_FILE, {"pair": {"named": "2026-12-15", "members": [
        {"zone": "app", "wo": "R"}, {"zone": "web", "wo": "W"},
    ]}})
    _set_row(ports, team, request, side)
    return repo, request, ports, team, tip, side, binary


@pytest.mark.parametrize("jin", [0, 2], ids=["jin-0", "jin-2"])
def test_join_resolved_set_member_keeps_partners(tmp_path, monkeypatch, capsys, jin):
    repo, request, ports, team, tip, side, binary = _set_resolve_case(tmp_path, monkeypatch, jin)
    with pytest.raises(SystemExit) as conflict:
        cmd_join(ports, team, SimpleNamespace(wo="R"))
    assert conflict.value.code == 2, capsys.readouterr()
    assert _git(repo, "rev-parse", "zone/app") == tip

    first = subprocess.run([binary, "resolve"], cwd=request, capture_output=True, text=True)
    assert "<<<<<<<" in (request / "shared.lock").read_text(), (first.stdout, first.stderr)
    (request / "shared.lock").write_text("resolved app\n")
    resolved = subprocess.run([binary, "resolve"], cwd=request, capture_output=True, text=True)
    assert resolved.returncode == 0, (resolved.stdout, resolved.stderr)
    _set_row(ports, team, request, side)
    capsys.readouterr()
    own = _git(request, "rev-parse", "HEAD")

    code = 0
    try:
        cmd_join(ports, team, SimpleNamespace(wo="R"))
    except SystemExit as stopped:
        code = stopped.code
    output = capsys.readouterr()
    zone = _git(repo, "rev-parse", "zone/app")
    if zone != tip:
        for commit in (side, own):
            assert subprocess.run(["git", "merge-base", "--is-ancestor", commit, zone], cwd=repo).returncode == 0, output
    else:
        assert (code, "web/W" in output.out) == (3, True), output
