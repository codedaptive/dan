# codechi:test zit
"""Landing set members whose held partner moved: join and tool-check on the merge."""
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.landing.checks.command import tool_check
from dan.landing.checks.set_check import tool_check_set
from dan.landing.folders import join as joining, sets
from dan.landing.land_files import SETS_FILE
from dan.landing.shared.records import save_record
from dan.model.errors import JjError, WujiRefused
from dan.paths.env_prefix import env_prefix
from dan.program.landing import open_landing


def standin_ting(tmp_path, ports, answers=None, code=0):
    executable = tmp_path / "fake-ccting"
    calls = tmp_path / "ting-calls.jsonl"
    default = json.dumps({"affectedTests": [], "completeness": {"complete": True, "reasons": []}, "staleFiles": []})
    executable.write_text(
        f"#!{sys.executable}\n"
        "import json, os, sys\n"
        f"with open({str(calls)!r}, 'a') as out:\n"
        "    out.write(json.dumps({'cwd': os.getcwd(), 'argv': sys.argv[1:]}) + '\\n')\n"
        "file = sys.argv[sys.argv.index('-f') + 1]\n"
        f"print({(answers or {})!r}.get(file, {default!r}))\n"
        f"sys.exit({code})\n"
    )
    executable.chmod(0o755)
    ports.ting = str(executable)
    return calls


def make_held_set_case(tmp_path: Path, monkeypatch, case: str, bin_dir: Path) -> tuple:
    for key in tuple(os.environ):
        if key.startswith(("GIT_", "CODETEAM_", env_prefix())):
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
    shared = case in ("held_partner_moved_shared", "held_partner_rewritten_shared", "held_partner_dropped_input")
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
    if case == "held_partner_moved_back":
        (web / "web/file").write_text("second web change\n")
        ports.history.wuji.save(web, ("web/file",), "second web work")
    if case == "held_partner_dropped_input":
        (web / "shared").write_text("inserted\n" + (web / "shared").read_text())
        git(web, "add", "--sparse", "shared")
        git(web, "commit", "--amend", "--no-edit")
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
    partner = () if wo == "OTHER" or case == "held_partner_missing" else ("web/rwt-WEB",)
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
                               ["web/WEB"] if case == "set_partner_order" else
                               ["web/WEB"] if (partner or case == "held_partner_missing") and case != "on_merge_unnamed" else []),
                  **({"base": ports.history.wuji.status(app)["base"]} if case == "on_merge_unnamed" else {})})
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
    if case in ("held_partner_moved_after_pass", "held_partner_moved_in_reach_then_out", "held_partner_moved_shared"):
        assert tool_check(ports, team, app, "APP", []) == 0
    if case == "held_partner_moved_in_reach_then_out":
        (web / "web/shared").mkdir()
        (web / "web/shared/file").write_text("in app scope\n")
        ports.history.wuji.save(web, ("web/shared/file",), "shared web work")
    if case in ("held_partner_moved", "held_partner_moved_refused", "held_partner_moved_after_pass",
                "held_partner_moved_shared", "partner_order_flips", "set_partner_order"):
        if shared:
            (web / "shared").write_text("inserted\n" + (web / "shared").read_text())
        else:
            (web / "web/file").write_text("web updated\n")
        ports.history.wuji.save(web, ("shared",) if shared else ("web/file",), "more web work")
    if case in ("held_partner_rewritten", "held_partner_rewritten_unrelated", "held_partner_rewritten_shared"):
        recorded = git(web, "rev-parse", "HEAD")
        if case == "held_partner_rewritten_unrelated":
            (web / "web/unrelated").write_text("unrelated\n")
            git(web, "add", "web/unrelated")
        elif case == "held_partner_rewritten_shared":
            (web / "shared").write_text("inserted\n" + (web / "shared").read_text())
            git(web, "add", "--sparse", "shared")
        git(web, "commit", "--amend", "-m", "rewritten web work")
        side = sets.partner_side(ports, team, "web/WEB")
        assert side == "refs/heads/req/web/rwt-WEB"
        assert subprocess.run(["git", "merge-base", "--is-ancestor", recorded, side], cwd=repo).returncode == 1
    return ports, team, git, repo, app, web, wo, marker


@pytest.fixture
def held_set_case(tmp_path, monkeypatch, request):
    return make_held_set_case(tmp_path, monkeypatch, request.param, Path(__file__).resolve().parents[3] / "bin")


@pytest.mark.xfail(strict=True, reason="app:APP now pins at zone/app and join WEB moves, after which wo-cut passes "
                   "refuse_stale_partners; the real wo-cut of APP then dies in ensure_ccwuji_repo, since this "
                   "fixture's main holds no zone paths (folders/setup.py reads them at main) and its own "
                   "wuji.initialize zones differ from setup's; fixture case handed back")
def test_real_member_join_clears_stale_partner_copy(tmp_path, monkeypatch, capsys):
    from dan.landing.wo_trees import cut

    ports, team, git, repo, _, web, _, _ = make_held_set_case(
        tmp_path, monkeypatch, "outside_set", Path(__file__).resolve().parents[3] / "bin")
    team.m["land"]["check_command"] = ["sh", "-c", "printf '{\"exit\":0,\"findings\":[]}'"]
    (web / "app").mkdir(exist_ok=True)
    (web / "app/stale").write_text("app work\n")
    git(web, "add", "--sparse", "app/stale")
    git(web, "commit", "-m", "old app work\n\nWuji-Zone: app\nWuji-Request: rwt-APP0")
    stale = git(web, "rev-parse", "HEAD")
    zone = tmp_path / "zwt/app"
    (zone / "app").mkdir(exist_ok=True)
    (zone / "app/stale").write_text("app work\n")
    git(zone, "add", "app/stale")
    git(zone, "commit", "-m", "new app work\n\nWuji-Zone: app\nWuji-Request: rwt-APP0")
    args = SimpleNamespace(zone="app", wo="APP", goal="g", done="d", with_=["web/WEB"])
    with pytest.raises(SystemExit) as refused:
        cut.cmd_wo_cut(ports, team, args)
    assert refused.value.code == 1
    stderr = capsys.readouterr().err
    assert stale in stderr
    assert f"codeteam-land {team.manifest} join WEB" in stderr

    try:
        joining.cmd_join(ports, team, SimpleNamespace(wo="WEB"))
    except SystemExit as stopped:
        join_code = stopped.code
    else:
        join_code = 0
    join_output = capsys.readouterr().out
    if join_code == 3 and join_output.startswith("moved WEB"):
        try:
            joining.cmd_join(ports, team, SimpleNamespace(wo="WEB"))
        except SystemExit as stopped:
            join_code = stopped.code
        else:
            join_code = 0
        join_output += capsys.readouterr().out
    try:
        cut.cmd_wo_cut(ports, team, args)
    except SystemExit as stopped:
        pytest.fail(f"join WEB exited {join_code}: {join_output}; wo-cut exited {stopped.code}: "
                    f"{capsys.readouterr().err}")
    assert team.wo_file("APP").exists()


@pytest.mark.parametrize("held_set_case", ["held_partner_moved", "on_full_merge", "outside_set", "old_base",
                                           "partner_order_flips", "set_partner_order", "set_replay"], indirect=True)
def test_join_with_held_set_partner(held_set_case, request, capsys, monkeypatch, tmp_path):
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
    assert tool_check_set(ports, team, "pair") == 0
    capsys.readouterr()
    if case == "set_replay":
        standin_ting(tmp_path, ports)
        zone = tmp_path / "zwt/app"
        (zone / "app").mkdir(exist_ok=True)
        (zone / "app/unrelated").write_text("unrelated\n")
        git(zone, "add", "app/unrelated")
        git(zone, "commit", "-m", "unrelated zone work")
        with pytest.raises(SystemExit) as moved:
            joining.cmd_join(ports, team, SimpleNamespace(wo=wo))
        assert moved.value.code == 3
        output = capsys.readouterr().out
        assert output.startswith("join APP: tool-check carried; ") and "ccting affected calls" not in output
        assert "\nmoved APP: rebased onto zone/app; tool-check carried" in output
        assert "tool-check not carried" not in output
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


@pytest.mark.parametrize("held_set_case", ["held_partner_moved_refused", "held_partner_missing"], indirect=True)
def test_tool_check_held_partner_merge(held_set_case, request, capsys):
    ports, team, _, _, app, _, wo, marker = held_set_case
    case = request.node.callspec.params["held_set_case"]
    if case == "held_partner_moved_refused":
        assert tool_check(ports, team, app, wo, []) == 0
        assert marker.exists()
        capsys.readouterr()
        with pytest.raises(SystemExit) as moved:
            joining.cmd_join(ports, team, SimpleNamespace(wo=wo))
        assert moved.value.code == 3
        assert "tool-check not carried: its pin moved" in capsys.readouterr().out
        assert tool_check_set(ports, team, "pair") == 0
        capsys.readouterr()
        joining.cmd_join(ports, team, SimpleNamespace(wo=wo))
        assert "joined APP" in capsys.readouterr().out
        return
    assert tool_check(ports, team, app, wo, []) == 2
    output = capsys.readouterr().out
    assert "tool-check: REFUSED:" in output
    assert "web" in output and "APP" in output
    assert "join APP" in output
    assert "the landing set lookup failed" not in output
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


@pytest.mark.parametrize("held_set_case", ["on_merge_unnamed"], indirect=True)
@pytest.mark.parametrize("status_error", [False, True, "vanished-sibling"],
                         ids=["wuji-names-none", "wuji-errors", "vanished-sibling"])
def test_tool_check_unnamed_partner_merge(held_set_case, status_error, monkeypatch, capsys, tmp_path):
    ports, team, _, _, app, _, wo, _ = held_set_case
    real_ccwuji = ports.history.codeteam_ccwuji
    status_calls = []
    sleeps = []
    if status_error == "vanished-sibling":
        monkeypatch.setattr(ports.clock, "sleep", sleeps.append)
        temporary_folder = ports.files.temporary_folder
        monkeypatch.setattr(ports.files, "temporary_folder",
                            lambda *, parent=None, prefix=None: temporary_folder(parent=tmp_path, prefix=prefix))

    def ccwuji(args, *a, **kw):
        if args == ["status"]:
            status_calls.append(1)
            if status_error == "vanished-sibling" and len(status_calls) == 3:
                raise WujiRefused({"verb": "status", "ok": False, "outcome": "failed", "exit": 5,
                                   "next": "repeat the same command",
                                   "lines": [f"git: no exit code: no folder at {tmp_path / 'other' / 'tree'}"]})
            if status_error is True:
                raise JjError("ccwuji status exited 1: wuji store locked")
            return {key: value for key, value in real_ccwuji(args, *a, **kw).items() if key != "partners"}
        return real_ccwuji(args, *a, **kw)

    monkeypatch.setattr(ports.history, "codeteam_ccwuji", ccwuji)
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
    result = tool_check(ports, team, app, wo, [])
    output = capsys.readouterr().out
    if status_error:
        assert result == 2
        assert "tool-check: REFUSED:" in output
        if status_error is True:
            assert "wuji store locked" in output
            assert not (team.dir / "checks/APP.jsonl").exists()
        else:
            assert sleeps == []
            assert json.loads((team.dir / "checks/APP.jsonl").read_text().splitlines()[-1])["exit"] == 2
    else:
        assert result == 0
        assert "app/file Reason:" in output
        assert "web/file Reason:" not in output
