# codechi:test zit
"""Landing set members whose held partner moved: join and tool-check on the merge."""
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.landing.checks.command import tool_check
from dan.landing.folders import join as joining
from dan.landing.land_files import SETS_FILE
from dan.landing.shared.records import save_record
from dan.program.landing import open_landing


def make_held_set_case(tmp_path: Path, monkeypatch, case: str, bin_dir: Path) -> tuple:
    for key in tuple(os.environ):
        if key.startswith(("GIT_", "CODETEAM_")):
            monkeypatch.delenv(key)
    monkeypatch.setenv("GIT_AUTHOR_NAME", "Test")
    monkeypatch.setenv("GIT_AUTHOR_EMAIL", "test@example.invalid")
    monkeypatch.setenv("GIT_COMMITTER_NAME", "Test")
    monkeypatch.setenv("GIT_COMMITTER_EMAIL", "test@example.invalid")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(cwd, *args):
        return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()

    git(repo, "init", "-b", "main")
    git(repo, "config", "user.name", "Test")
    git(repo, "config", "user.email", "test@example.invalid")
    git(repo, "commit", "--allow-empty", "-m", "base")
    git(tmp_path, "init", "--bare", str(tmp_path / "origin.git"))
    git(repo, "remote", "add", "origin", str(tmp_path / "origin.git"))
    git(repo, "push", "origin", "main")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path}"\nbase = "main"\n'
                        '[land]\nenabled = true\nv55 = true\n'
                        '[[lanes]]\nname = "app"\npath = "app"\n'
                        + ('owns = ["web/shared"]\n' if case == "held_partner_moved_in_reach_then_out" else '')
                        + '[[lanes]]\nname = "web"\npath = "web"\n')
    ports = open_landing(bin_dir)
    team = ports.team(manifest)
    ports.history.wuji.initialize(repo, "main", "integration", team.zones)
    for zone in ("app", "web"):
        ports.history.wuji.zone_folder(repo, zone, tmp_path / "zwt" / zone)
    save_record(ports, team.dir / SETS_FILE, {"pair": {"named": "2026-12-15", "members": [
        {"zone": "app", "wo": "APP"}, {"zone": "web", "wo": "WEB"},
    ]}})
    web = tmp_path / "wo/web/rwt-WEB"
    ports.history.wuji.request_folder(repo, "web", "rwt-WEB", web, ("web",))
    (web / "web").mkdir()
    (web / "web/file").write_text("web\n")
    ports.history.wuji.save(web, ("web/file",), "web work")
    team.save_wo({"wo": "WEB", "zone": "web", "workspace": "rwt-WEB", "bookmark": "zone/web",
                  "tree": str(web), "paths": ["web"]})
    wo = "OTHER" if case in ("outside_set", "old_base") else "APP"
    app = tmp_path / "wo/app" / f"rwt-{wo}"
    partner = () if wo == "OTHER" else ("web/rwt-WEB",)
    ports.history.wuji.request_folder(repo, "app", f"rwt-{wo}", app, ("app",), partners=partner)
    (app / "app").mkdir()
    (app / "app/file").write_text("app\n")
    ports.history.wuji.save(app, ("app/file",), "app work")
    team.save_wo({"wo": wo, "zone": "app", "workspace": f"rwt-{wo}", "bookmark": "zone/app",
                  "tree": str(app), "paths": ["app"], "partners": ["web/WEB"] if partner else []})
    if case == "old_base":
        newer = tmp_path / "wo/app/rwt-NEWER"
        ports.history.wuji.request_folder(repo, "app", "rwt-NEWER", newer, ("app",))
        (newer / "app").mkdir()
        (newer / "app/newer").write_text("newer\n")
        ports.history.wuji.save(newer, ("app/newer",), "newer work")
        ports.history.wuji.join(newer)
        team.m["land"]["jin"] = 2
    marker = tmp_path / "check-ran"
    team.m["land"]["check_command"] = [
        "sh", "-c", 'touch "$1"; if git cat-file -e HEAD:app/file && git cat-file -e HEAD:web/file; then '
        'printf "{\\"exit\\":0,\\"findings\\":[]}"; exit 0; else '
        'printf "{\\"exit\\":1,\\"findings\\":[]}"; exit 1; fi', "check", str(marker),
    ]
    if case in ("held_partner_moved_after_pass", "held_partner_moved_in_reach_then_out"):
        assert tool_check(ports, team, app, "APP", []) == 0
    if case == "held_partner_moved_in_reach_then_out":
        (web / "web/shared").mkdir()
        (web / "web/shared/file").write_text("in app scope\n")
        ports.history.wuji.save(web, ("web/shared/file",), "shared web work")
    if case in ("held_partner_moved", "held_partner_moved_refused", "held_partner_moved_after_pass"):
        (web / "web/file").write_text("web updated\n")
        ports.history.wuji.save(web, ("web/file",), "more web work")
    return ports, team, git, repo, app, web, wo, marker


@pytest.fixture
def held_set_case(tmp_path, monkeypatch, request):
    return make_held_set_case(tmp_path, monkeypatch, request.param, Path(__file__).resolve().parents[3] / "bin")


@pytest.mark.parametrize("held_set_case", ["held_partner_moved", "on_full_merge", "outside_set", "old_base"], indirect=True)
def test_join_with_held_set_partner(held_set_case, request, capsys):
    ports, team, git, repo, app, web, wo, _ = held_set_case
    case = request.node.callspec.params["held_set_case"]
    if case == "old_base":
        zone_tip = git(repo, "rev-parse", "zone/app")
        assert subprocess.run(["git", "merge-base", "--is-ancestor", zone_tip, "HEAD"], cwd=app).returncode == 1
        with pytest.raises(SystemExit) as moved:
            joining.cmd_join(ports, team, SimpleNamespace(wo=wo))
        assert moved.value.code == 3
        assert "moved OTHER: rebased onto zone/app; run tool-check and join again" in capsys.readouterr().out
        git(app, "merge-base", "--is-ancestor", zone_tip, "HEAD")
        assert git(repo, "rev-parse", "zone/app") == zone_tip
        assert "app/file" not in git(repo, "ls-tree", "-r", "--name-only", "zone/app").splitlines()
        return
    if case == "outside_set":
        with pytest.raises(SystemExit) as refusal:
            joining.cmd_join(ports, team, SimpleNamespace(wo=wo))
        assert refusal.value.code == 3
        assert "no passing tool-check" in capsys.readouterr().out
        return
    if case == "held_partner_moved":
        tip = git(web, "rev-parse", "HEAD")
        with pytest.raises(SystemExit) as moved:
            joining.cmd_join(ports, team, SimpleNamespace(wo=wo))
        assert moved.value.code == 3
        assert capsys.readouterr().out.startswith("moved APP")
        git(app, "merge-base", "--is-ancestor", tip, "HEAD")
    assert tool_check(ports, team, app, wo, []) == 0
    capsys.readouterr()
    joining.cmd_join(ports, team, SimpleNamespace(wo=wo))
    assert "joined APP" in capsys.readouterr().out


@pytest.mark.parametrize("held_set_case", ["held_partner_moved_refused"], indirect=True)
def test_tool_check_held_partner_moved_refused(held_set_case, capsys):
    ports, team, _, _, app, _, wo, marker = held_set_case
    assert tool_check(ports, team, app, wo, []) == 2
    output = capsys.readouterr().out
    assert "tool-check: REFUSED:" in output
    assert "join APP" in output
    assert not marker.exists()
    assert not (team.dir / "checks/APP.jsonl").exists()
