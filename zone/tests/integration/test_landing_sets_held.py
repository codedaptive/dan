# codechi:test zit
"""Landing set members whose held partner moved: join and tool-check on the merge."""
import json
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
    shared = case in ("jin_partner_moved_shared", "held_partner_moved_shared")
    if shared or case == "lone_shared":
        (repo / "shared").write_text("".join(f"line {i}\n" for i in range(20)))
        git(repo, "add", "shared")
    git(repo, "commit", "--allow-empty", "-m", "base")
    git(tmp_path, "init", "--bare", str(tmp_path / "origin.git"))
    git(repo, "remote", "add", "origin", str(tmp_path / "origin.git"))
    git(repo, "push", "origin", "main")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path}"\nbase = "main"\n'
                        '[land]\nenabled = true\nv55 = true\n'
                        '[[lanes]]\nname = "app"\npath = "app"\n'
                        + ('owns = ["web/shared"]\n' if case == "held_partner_moved_in_reach_then_out" else '')
                        + '[[lanes]]\nname = "web"\npath = "web"\n'
                        + ('[[lanes]]\nname = "api"\npath = "api"\n'
                           if case in ("partner_order_flips", "set_partner_order") else '')
                        + ('[[lanes]]\nname = "core"\npath = "core"\n' if case == "set_partner_order" else ''))
    ports = open_landing(bin_dir)
    team = ports.team(manifest)
    ports.history.wuji.initialize(repo, "main", "integration", team.zones)
    for zone in team.zones:
        ports.history.wuji.zone_folder(repo, zone, tmp_path / "zwt" / zone)
    members = [{"zone": "app", "wo": "APP"}, {"zone": "web", "wo": "WEB"}]
    if case == "set_partner_order":
        members.append({"zone": "core", "wo": "CORE"})
    if case in ("partner_order_flips", "set_partner_order"):
        members.append({"zone": "api", "wo": "API"})
    save_record(ports, team.dir / SETS_FILE, {"pair": {"named": "2026-12-15", "members": members}})
    web = tmp_path / "wo/web/rwt-WEB"
    ports.history.wuji.request_folder(repo, "web", "rwt-WEB", web, ("web",))
    (web / "web").mkdir()
    (web / "web/file").write_text("web\n")
    ports.history.wuji.save(web, ("web/file",), "web work")
    team.save_wo({"wo": "WEB", "zone": "web", "workspace": "rwt-WEB", "bookmark": "zone/web",
                  "tree": str(web), "paths": ["web"]})
    extra_zones = ("api", "core") if case == "set_partner_order" else ("api",) if case == "partner_order_flips" else ()
    for zone in extra_zones:
        name = zone.upper()
        folder = tmp_path / "wo" / zone / f"rwt-{name}"
        ports.history.wuji.request_folder(repo, zone, f"rwt-{name}", folder, (zone,))
        (folder / zone).mkdir()
        (folder / zone / "file").write_text(f"{zone}\n")
        ports.history.wuji.save(folder, (f"{zone}/file",), f"{zone} work")
        team.save_wo({"wo": name, "zone": zone, "workspace": f"rwt-{name}", "bookmark": f"zone/{zone}",
                      "tree": str(folder), "paths": [zone]})
    wo = "OTHER" if case in ("outside_set", "old_base", "lone_shared") else "APP"
    app = tmp_path / "wo/app" / f"rwt-{wo}"
    partner = () if wo == "OTHER" else ("web/rwt-WEB",)
    if case == "partner_order_flips":
        partner = ("web/rwt-WEB", "api/rwt-API")
    ports.history.wuji.request_folder(repo, "app", f"rwt-{wo}", app, ("app",), partners=partner)
    (app / "app").mkdir()
    (app / "app/file").write_text("app\n")
    if shared or case == "lone_shared":
        path = app / "shared"
        path.write_text(path.read_text().replace("line 19\n", "app change\n"))
    ports.history.wuji.save(app, ("app/file", "shared") if shared or case == "lone_shared" else ("app/file",), "app work")
    team.save_wo({"wo": wo, "zone": "app", "workspace": f"rwt-{wo}", "bookmark": "zone/app",
                  "tree": str(app), "paths": ["app"],
                  "partners": (["web/WEB", "api/API"] if case == "partner_order_flips" else
                               ["web/WEB"] if partner else [])})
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
    if case in ("held_partner_moved_after_pass", "held_partner_moved_in_reach_then_out", "jin_partner_moved",
                "jin_partner_moved_shared", "held_partner_moved_shared", "jin_partner_moved_during_proof"):
        assert tool_check(ports, team, app, "APP", []) == 0
    if case == "held_partner_moved_in_reach_then_out":
        (web / "web/shared").mkdir()
        (web / "web/shared/file").write_text("in app scope\n")
        ports.history.wuji.save(web, ("web/shared/file",), "shared web work")
    if case in ("held_partner_moved", "held_partner_moved_refused", "held_partner_moved_after_pass", "jin_partner_moved",
                "jin_partner_moved_shared", "held_partner_moved_shared", "partner_order_flips", "set_partner_order"):
        if shared:
            (web / "shared").write_text("inserted\n" + (web / "shared").read_text())
        else:
            (web / "web/file").write_text("web updated\n")
        ports.history.wuji.save(web, ("shared",) if shared else ("web/file",), "more web work")
    return ports, team, git, repo, app, web, wo, marker


@pytest.fixture
def held_set_case(tmp_path, monkeypatch, request):
    return make_held_set_case(tmp_path, monkeypatch, request.param, Path(__file__).resolve().parents[3] / "bin")


@pytest.mark.parametrize("held_set_case", ["held_partner_moved", "on_full_merge", "outside_set", "old_base", "jin_partner_moved", "jin_partner_moved_shared", "jin_partner_moved_during_proof", "partner_order_flips", "set_partner_order"], indirect=True)
def test_join_with_held_set_partner(held_set_case, request, capsys, monkeypatch):
    ports, team, git, repo, app, web, wo, _ = held_set_case
    case = request.node.callspec.params["held_set_case"]
    reverse = True
    observed_orders = []
    join_partners = []
    if case in ("partner_order_flips", "set_partner_order"):
        real_join = ports.history.join

        def join(*args, **kwargs):
            join_partners.append(kwargs["with_"])
            return real_join(*args, **kwargs)

        monkeypatch.setattr(ports.history, "join", join)
    if case == "partner_order_flips":
        real_ccwuji = ports.history.codeteam_ccwuji

        def ccwuji(args, *a, **kw):
            answer = real_ccwuji(args, *a, **kw)
            if args == ["status"] and len(answer.get("partners", [])) == 2:
                answer["partners"] = sorted(answer["partners"], key=lambda p: p["zone"], reverse=reverse)
                observed_orders.append((reverse, tuple(p["zone"] for p in answer["partners"])))
            return answer

        monkeypatch.setattr(ports.history, "codeteam_ccwuji", ccwuji)
    if case in ("jin_partner_moved", "jin_partner_moved_shared", "jin_partner_moved_during_proof"):
        calls = []
        record = team.dir / "checks/APP.jsonl"
        original = json.loads(record.read_text().splitlines()[0])

        def prove(root, *, level, base, env):
            calls.append((base, ports.history.wuji.status(root)["base"], git(repo, "rev-parse", "zone/app")))
            if case == "jin_partner_moved_during_proof" and len(calls) == 1:
                (web / "web/file").write_text("web updated during proof\n")
                ports.history.wuji.save(web, ("web/file",), "web work during proof")
            return {"exit": 0, "tests": [], "findings": [], "refusal": None}

        team.m["land"]["jin"] = 2
        ports.jin = SimpleNamespace(prove=prove)
        exit_code = None
        try:
            joining.cmd_join(ports, team, SimpleNamespace(wo=wo))
        except SystemExit as exc:
            exit_code = exc.code
        assert exit_code is None
        assert "joined APP" in capsys.readouterr().out
        assert any(json.loads(line).get("carried_from") == original["tree"] for line in record.read_text().splitlines()[1:])
        assert len(calls) == 2
        assert all(expected != zone for _, expected, zone in calls)
        assert [actual for actual, _, _ in calls] == [expected for _, expected, _ in calls]
        return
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
    if case in ("held_partner_moved", "partner_order_flips", "set_partner_order"):
        tip = git(web, "rev-parse", "HEAD")
        with pytest.raises(SystemExit) as moved:
            joining.cmd_join(ports, team, SimpleNamespace(wo=wo))
        assert moved.value.code == 3
        assert capsys.readouterr().out.startswith("moved APP")
        git(app, "merge-base", "--is-ancestor", tip, "HEAD")
    if case == "set_partner_order":
        assert join_partners == [("web/rwt-WEB", "api/rwt-API", "core/rwt-CORE")]
    assert tool_check(ports, team, app, wo, []) == 0
    capsys.readouterr()
    reverse = False
    try:
        joining.cmd_join(ports, team, SimpleNamespace(wo=wo))
    except SystemExit as stopped:
        exit_code = stopped.code
    else:
        exit_code = 0
    if case == "partner_order_flips":
        assert (True, ("web", "api")) in observed_orders
        assert (False, ("api", "web")) in observed_orders
        assert join_partners == [("web/rwt-WEB", "api/rwt-API"), ("web/rwt-WEB", "api/rwt-API")]
    assert exit_code == 0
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


@pytest.mark.parametrize("held_set_case", ["on_full_merge", "outside_set"], indirect=True)
def test_tool_check_charges_only_own_changes(held_set_case, capsys):
    ports, team, _, _, app, _, wo, _ = held_set_case
    team.m["land"]["check_command"] = [
        "python3", "-c",
        "import json, subprocess, sys\n"
        "paths = subprocess.check_output(['git', 'diff', '--name-only', sys.argv[1], 'HEAD'], text=True).splitlines()\n"
        "findings = [dict(path=p, line=None, rule='changed', what='changed', kind='quality', severity='error') for p in paths]\n"
        "code = int(bool(findings))\n"
        "print(json.dumps(dict(exit=code, findings=findings)))\n"
        "sys.exit(code)",
        "{base}",
    ]
    assert tool_check(ports, team, app, wo, []) == 0
    output = capsys.readouterr().out
    assert "app/file Reason:" in output
    assert "web/file Reason:" not in output
