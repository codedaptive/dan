# codechi:test zit
"""Tool-check in a request folder that still holds a partner's commits, and the shared two-zone case."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from dan.landing.checks.command import tool_check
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
    shared = case == "lone_shared"
    if shared:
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
                        '[[lanes]]\nname = "web"\npath = "web"\n')
    ports = open_landing(bin_dir)
    team = ports.team(manifest)
    ports.history.wuji.initialize(repo, "main", "integration", team.zones)
    for zone in team.zones:
        ports.history.wuji.zone_folder(repo, zone, tmp_path / "zwt" / zone)
    members = [{"zone": "app", "wo": "APP"}, {"zone": "web", "wo": "WEB"}]
    save_record(ports, team.dir / SETS_FILE, {"pair": {"named": "2026-12-15", "members": members}})
    web = tmp_path / "wo/web/rwt-WEB"
    ports.history.wuji.request_folder(repo, "web", "rwt-WEB", web, ("web",))
    (web / "web").mkdir(exist_ok=True)
    (web / "web/file").write_text("web\n")
    ports.history.wuji.save(web, ("web/file",), "web work")
    team.save_wo({"wo": "WEB", "zone": "web", "workspace": "rwt-WEB", "bookmark": "zone/web",
                  "tree": str(web), "paths": ["web"]})
    wo = "OTHER" if case in ("outside_set", "lone_shared") else "APP"
    app = tmp_path / "wo/app" / f"rwt-{wo}"
    partner = () if wo == "OTHER" else ("web/rwt-WEB",)
    ports.history.wuji.request_folder(repo, "app", f"rwt-{wo}", app, ("app",), partners=partner)
    (app / "app").mkdir(exist_ok=True)
    (app / "app/file").write_text("app\n")
    if shared:
        path = app / "shared"
        path.write_text(path.read_text().replace("line 19\n", "app change\n"))
    ports.history.wuji.save(app, ("app/file", "shared") if shared else ("app/file",), "app work")
    team.save_wo({"wo": wo, "zone": "app", "workspace": f"rwt-{wo}", "bookmark": "zone/app",
                  "tree": str(app), "paths": ["app"],
                  "partners": ["web/WEB"] if partner and case != "on_merge_unnamed" else [],
                  **({"base": ports.history.wuji.status(app)["base"]} if case == "on_merge_unnamed" else {})})
    marker = tmp_path / "check-ran"
    team.m["land"]["check_command"] = [
        "sh", "-c", 'touch "$1"; if git cat-file -e HEAD:app/file && git cat-file -e HEAD:web/file; then '
        'printf "{\\"exit\\":0,\\"findings\\":[]}"; exit 0; else '
        'printf "{\\"exit\\":1,\\"findings\\":[]}"; exit 1; fi', "check", str(marker),
    ]
    return ports, team, git, repo, app, web, wo, marker


@pytest.fixture
def held_set_case(tmp_path, monkeypatch, request):
    return make_held_set_case(tmp_path, monkeypatch, request.param, Path(__file__).resolve().parents[3] / "bin")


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
            assert not (team.dir / "checks/APP.jsonl").exists()
    else:
        assert result == 0
        assert "app/file Reason:" in output
        assert "web/file Reason:" not in output
