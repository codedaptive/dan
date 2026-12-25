# codechi:test zit
import json
import os
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.failures.parse_fault_line import parse_fault_line
from dan.landing.checks.command import tool_check
from dan.landing.folders.join import cmd_join
from dan.landing.folders.remove import cmd_folder_remove
from dan.landing.folders.zone_push_command import cmd_zone_push
from dan.landing.folders.zit import cmd_zit
from dan.landing.land_files import RETIRED_SETS_DIR, SETS_FILE
from dan.landing.moves.record_zone_base import record_zone_base
from dan.paths.env_prefix import env_prefix
from dan.paths.fault_log import fault_log_path
from dan.program.landing import open_landing


@pytest.fixture
def zone_push_case(tmp_path, monkeypatch):
    for key in tuple(os.environ):
        if key.startswith(("GIT_", "CODETEAM_", env_prefix())):
            monkeypatch.delenv(key)
    for key, value in {"GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
                       "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.invalid",
                       "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}.items():
        monkeypatch.setenv(key, value)

    def git(cwd, *args):
        return subprocess.run(["git", *map(str, args)], cwd=cwd, check=True,
                              capture_output=True, text=True).stdout.strip()

    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-b", "develop-1.x")
    git(repo, "config", "user.name", "Test")
    git(repo, "config", "user.email", "test@example.invalid")
    for zone in ("app", "web"):
        (repo / zone).mkdir()
        (repo / zone / "base").write_text("base\n")
    git(repo, "add", "app/base", "web/base")
    git(repo, "commit", "-m", "base")
    remote = tmp_path / "remote.git"
    git(tmp_path, "init", "--bare", remote)
    git(repo, "remote", "add", "backup", "ssh://checkpoints.invalid/backup.git")
    git(repo, "config", f"url.{remote}.insteadOf", "ssh://checkpoints.invalid/backup.git")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path}"\nbase = "develop-1.x"\n'
                        'heads_remote = "backup"\n[land]\nenabled = true\nv55 = true\n'
                        'jin = 0\n[[lanes]]\nname = "app"\npath = "app"\n'
                        '[[lanes]]\nname = "web"\npath = "web"\n')
    ports = open_landing(Path(__file__).resolve().parents[3] / "bin")
    ports.home = tmp_path / "home"
    team = ports.team(manifest)
    team.m["land"]["check_command"] = ["sh", "-c", "printf '%s' '{\"exit\":0,\"findings\":[]}'"]
    ports.history.wuji.initialize(repo, "develop-1.x", "integration", team.zones)
    ports.history.wuji.zone_folder(repo, "app", tmp_path / "zwt/app")
    tree = tmp_path / "wo/app/APP"
    ports.history.wuji.request_folder(repo, "app", "rwt-APP", tree, ("app",))
    (tree / "app/file").write_text("work\n")
    ports.history.wuji.save(tree, ("app/file",), "request work")
    team.save_wo({"wo": "APP", "zone": "app", "workspace": "rwt-APP", "bookmark": "zone/app",
                  "tree": str(tree), "paths": ["app"]})
    assert tool_check(ports, team, tree, "APP", []) == 0
    return SimpleNamespace(ports=ports, team=team, git=git, repo=repo, tree=tree, remote=remote)


def _exit(call, *args):
    try:
        result = call(*args)
    except SystemExit as exc:
        return exc.code
    return result or 0


def _faults(c):
    path = fault_log_path(c.ports.home)
    return [parse_fault_line(line) for line in path.read_text().splitlines()] if path.exists() else []


def _refs(c):
    rows = c.git(c.remote, "for-each-ref", "--format=%(refname) %(objectname)").splitlines()
    return dict(row.split() for row in rows)


@pytest.mark.parametrize("case", ["push", "pushed-by-hand", "refused-retry", "read-back-mismatch", "unreachable",
                                   "local-only", "none", "local-path", "file-url", "missing-named", "missing-origin",
                                   "no-pass", "failed-zit", "dirty", "extra-commit",
                                   "uncontained-request", "missing-contained", "missing-uncontained"])
def test_cmd_zone_push(zone_push_case, capsys, monkeypatch, case):
    c = zone_push_case
    request_tip = c.git(c.tree, "rev-parse", "HEAD")
    assert _exit(cmd_join, c.ports, c.team, SimpleNamespace(wo="APP")) == 0
    output = capsys.readouterr().out
    assert "joined APP: zone/app" in output
    tip = c.git(c.repo, "rev-parse", "zone/app")
    assert tip == request_tip
    assert c.tree.exists() and c.team.wo_file("APP").exists()
    assert c.team.wo("APP")["joined_tip"] == tip
    assert "joined" in c.team.wo("APP")
    retired = c.team.wo_file("APP").with_suffix(".retired.json")
    assert not retired.exists()
    if case != "no-pass":
        c.team.log({"zit": "zone/app", "commit": tip, "tip": tip, "passed": case != "failed-zit"})
    if case == "local-only":
        c.team.m["local_only"] = True
    if case == "none":
        c.team.m["heads_remote"] = "none"
    if case in ("local-path", "file-url"):
        url = c.remote if case == "local-path" else c.remote.as_uri()
        c.git(c.repo, "remote", "set-url", "backup", url)
    if case == "missing-named":
        c.team.m["heads_remote"] = "nosuch"
    if case == "missing-origin":
        c.team.m.pop("heads_remote")
    if case == "unreachable":
        c.remote.rename(c.remote.with_name("away.git"))
    if case in ("uncontained-request", "missing-uncontained"):
        other_tree = c.tree.parent / "OTHER"
        c.ports.history.wuji.request_folder(c.repo, "app", "rwt-OTHER", other_tree, ("app",))
        (other_tree / "app/other").write_text("other work")
        c.ports.history.wuji.save(other_tree, ("app/other",), "other work")
        other = c.git(other_tree, "rev-parse", "HEAD")
        c.team.save_wo({"wo": "OTHER", "zone": "app", "workspace": "rwt-OTHER",
                        "bookmark": "zone/app", "tree": str(other_tree),
                        "joined": "now", "joined_tip": other})
    if case in ("missing-contained", "missing-uncontained"):
        missing_tree = c.tree if case == "missing-contained" else other_tree
        shutil.rmtree(missing_tree)
        assert str(missing_tree) in c.git(c.repo, "worktree", "list", "--porcelain")
    if case == "push":
        (c.repo / ".git/info/exclude").write_text("target/\n.ccting/\nscratch/\n")
        for name in ("target", ".ccting", "scratch"):
            (c.tree / name).mkdir()
            (c.tree / name / "data").write_text("local data")
        (c.tree / ".ccting/ccting.db").write_text("own index")
        ting_log = c.repo.parent / "ting.log"
        listing = json.dumps({"projects": [{"root": str(c.tree)}]})
        for tool in ("ccting", "tingclean"):
            (c.repo.parent / tool).write_text(
                f"#!/bin/sh\nprintf '%s\\n' \"{tool} $*\" >> '{ting_log}'\n"
                f"if [ \"$*\" = \"project list --json\" ]; then printf '%s\\n' '{listing}'; fi\n")
            (c.repo.parent / tool).chmod(0o755)
        monkeypatch.setattr(c.ports, "find_tool", lambda name: (str(c.repo.parent / name), [])
                            if name in ("ccting", "tingclean") else (None, []))
    if case == "pushed-by-hand":
        c.git(c.repo, "push", "backup", f"{tip}:refs/heads/zone/1.x/app")
        (c.remote / "hooks/pre-receive").write_text("#!/bin/sh\nexit 1\n")
        (c.remote / "hooks/pre-receive").chmod(0o755)
    if case == "refused-retry":
        hook = c.remote / "hooks/pre-receive"
        hook.write_text("#!/bin/sh\nexit 1\n")
        hook.chmod(0o755)
    if case == "read-back-mismatch":
        hook = c.remote / "hooks/post-receive"
        hook.write_text('#!/bin/sh\nwhile read old new ref; do git update-ref "$ref" "${new}^"; done\n')
        hook.chmod(0o755)
    if case == "dirty":
        (c.tree / "app/unsaved").write_text("unsaved")
    if case == "extra-commit":
        (c.tree / "app/extra").write_text("extra")
        c.git(c.tree, "add", "app/extra")
        c.git(c.tree, "commit", "-m", "extra")
        extra = c.git(c.tree, "rev-parse", "HEAD")
    args = SimpleNamespace(zone="app")
    result = _exit(cmd_zone_push, c.ports, c.team, args)
    output = capsys.readouterr().out
    no_remote = [line for line in output.splitlines() if line.startswith("zone-push app: no remote")]
    assert len(no_remote) == (1 if case in ("local-only", "none") else 0)
    if no_remote:
        assert {"local-only": "local_only", "none": "heads_remote none"}[case] in no_remote[0]
        assert "local close" in no_remote[0]
    if case in ("refused-retry", "read-back-mismatch", "unreachable", "local-path", "file-url", "missing-named",
                "missing-origin", "no-pass", "failed-zit"):
        assert result == (3 if case in ("no-pass", "failed-zit") else 7)
        assert c.tree.exists() and c.team.wo_file("APP").exists() and not retired.exists()
        if case == "read-back-mismatch":
            assert _refs(c) == {"refs/heads/zone/1.x/app": c.git(c.repo, "rev-parse", f"{tip}^")}
        elif case != "unreachable":
            assert not _refs(c)
        if case in ("no-pass", "failed-zit"):
            assert any(line.startswith("zone-push app: REFUSED") for line in output.splitlines())
            assert not _faults(c)
            return
        faults = _faults(c)
        assert len(faults) == 1
        reason = {"refused-retry": "zone-push-refused ", "read-back-mismatch": "zone-push-read-back ",
                  "unreachable": "zone-push-unreachable ", "local-path": "zone-push-no-remote",
                  "file-url": "zone-push-no-remote", "missing-named": "zone-push-unreachable ",
                  "missing-origin": "zone-push-unreachable "}[case]
        assert faults[0].reason.startswith(reason)
        assert faults[0].tool == ("land" if case == "read-back-mismatch" else "creator")
        if case in ("missing-named", "missing-origin"):
            key = "heads_remote nosuch" if case == "missing-named" else "origin"
            assert faults[0].reason.startswith(f"zone-push-unreachable {key} zone/1.x/app {tip}")
            assert faults[0].reason.endswith(": no such remote")
            assert faults[0].reason in output
            return
        assert "backup" in faults[0].reason
        if case == "read-back-mismatch":
            assert faults[0].reason.endswith(f": the remote holds {c.git(c.repo, 'rev-parse', f'{tip}^')}")
            assert faults[0].reason in output
        if case in ("local-path", "file-url"):
            return
        assert "zone/1.x/app" in faults[0].reason and tip in faults[0].reason
        if case == "unreachable":
            c.remote.with_name("away.git").rename(c.remote)
        else:
            hook.unlink()
        assert _exit(cmd_zone_push, c.ports, c.team, args) == 0
        output = capsys.readouterr().out
    else:
        assert result == (6 if case in ("dirty", "extra-commit") else 0)
    assert not c.team.wo_file("APP").exists()
    record = json.loads(retired.read_text())
    assert record["closed"]["joined"] == tip
    assert record["closed"]["zit"] == tip
    assert "closed APP:" in output
    if case in ("uncontained-request", "missing-uncontained"):
        assert other_tree.exists() == (case == "uncontained-request")
        assert c.team.wo_file("OTHER").exists()
        assert not c.team.wo_file("OTHER").with_suffix(".retired.json").exists()
    if case == "missing-uncontained":
        faults = _faults(c)
        assert len(faults) == 1
        assert faults[0].reason.startswith("zone-push-") and "OTHER" in faults[0].reason
        assert faults[0].tool == "coord-app"
    if case not in ("local-only", "none"):
        assert _refs(c)["refs/heads/zone/1.x/app"] == tip
        assert record["closed"] == {"joined": tip, "zit": tip, "remote": "backup", "branch": "zone/1.x/app",
                                    "pushed": tip, "read_back": tip,
                                    **({"folder": "already removed"} if case == "missing-contained" else {})}
        assert f"zone-push app: pushed {tip} to backup zone/1.x/app" in output
    else:
        assert not _refs(c) and not _faults(c)
    if case in ("dirty", "extra-commit"):
        assert c.tree.exists() and "removed_by" not in record
        assert "kept APP:" in output and "folder-remove APP removes it" in output
        assert len(_faults(c)) == 1
        if case == "dirty":
            assert (c.tree / "app/unsaved").read_text() == "unsaved"
        else:
            assert c.git(c.tree, "rev-parse", "HEAD") == extra
            assert _exit(cmd_folder_remove, c.ports, c.team,
                         SimpleNamespace(wo="APP", force=True, drop=True, reason="discard extra")) == 0
            assert not c.tree.exists()
    else:
        assert record["removed_by"] == "zone-push"
        assert not c.tree.exists()
        assert str(c.tree) not in c.git(c.repo, "worktree", "list", "--porcelain")
        assert not c.git(c.repo, "for-each-ref", "refs/heads/req/app/rwt-APP")
        if case == "push":
            kept = c.git(c.repo, "for-each-ref", "--format=%(objectname)", "refs/wuji/dropped/app/rwt-APP/")
            assert request_tip in kept.splitlines()
            calls = ting_log.read_text().splitlines()
            assert f"ccting project remove {c.tree}" in calls
            assert not [call for call in calls if "uninit" in call or call.startswith("tingclean")]


def test_cmd_zone_push_replayed_tip(zone_push_case):
    c = zone_push_case
    args = SimpleNamespace(zone="app")
    assert _exit(cmd_join, c.ports, c.team, SimpleNamespace(wo="APP")) == 0
    original = c.git(c.repo, "rev-parse", "zone/app")
    c.team.log({"zit": "zone/app", "commit": original, "tip": original, "passed": True})
    assert _exit(cmd_zone_push, c.ports, c.team, args) == 0
    other_tree = c.tree.parent / "OTHER"
    c.ports.history.wuji.request_folder(c.repo, "app", "rwt-OTHER", other_tree, ("app",))
    (other_tree / "app/other").write_text("other work\n")
    c.ports.history.wuji.save(other_tree, ("app/other",), "other work")
    c.team.save_wo({"wo": "OTHER", "zone": "app", "workspace": "rwt-OTHER", "bookmark": "zone/app",
                    "tree": str(other_tree), "paths": ["app"]})
    assert tool_check(c.ports, c.team, other_tree, "OTHER", []) == 0
    assert _exit(cmd_join, c.ports, c.team, SimpleNamespace(wo="OTHER")) == 0
    other = c.git(c.repo, "rev-parse", "zone/app")
    assert other == c.git(other_tree, "rev-parse", "HEAD")
    base = c.git(c.repo, "rev-parse", "develop-1.x")
    tree = c.git(c.repo, "rev-parse", original + "^{tree}")
    other_content = c.git(c.repo, "rev-parse", other + "^{tree}")
    new_base = c.git(c.repo, "commit-tree", tree, "-p", base, "-m", "new develop")
    c.git(c.repo, "update-ref", "refs/heads/develop-1.x", new_base)
    replay1 = c.git(c.repo, "commit-tree", tree, "-p", new_base, "-m", "replayed zone")
    replay2 = c.git(c.repo, "commit-tree", other_content, "-p", replay1, "-m", "replayed other")
    assert c.git(c.repo, "cherry", replay2, other, original) == f"- {other}"
    c.git(c.repo, "update-ref", "refs/heads/zone/app", replay2)
    record_zone_base(c.ports, c.team, "app", new_base)
    c.team.log({"zit": "zone/app", "commit": replay2, "tip": replay2, "passed": True})
    assert _exit(cmd_zone_push, c.ports, c.team, args) == 0
    branch = "refs/heads/zone-replay/1.x/app/" + new_base[:12]
    assert _refs(c) == {"refs/heads/zone/1.x/app": original, branch: replay2}
    assert not c.team.wo_file("OTHER").exists()
    retired = json.loads(c.team.wo_file("OTHER").with_suffix(".retired.json").read_text())
    assert retired["closed"]["branch"] == branch.removeprefix("refs/heads/")
    assert retired["removed_by"] == "zone-push"
    assert not other_tree.exists()
    later = c.git(c.repo, "commit-tree", other_content, "-p", replay2, "-m", "later zone work")
    c.git(c.repo, "update-ref", "refs/heads/zone/app", later)
    c.team.log({"zit": "zone/app", "commit": later, "tip": later, "passed": True})
    assert _exit(cmd_zone_push, c.ports, c.team, args) == 0
    assert _refs(c) == {"refs/heads/zone/1.x/app": original, branch: later}


def test_cmd_zit_pushes_on_pass(zone_push_case, capsys):
    c = zone_push_case
    assert _exit(cmd_join, c.ports, c.team, SimpleNamespace(wo="APP")) == 0
    tip = c.git(c.repo, "rev-parse", "zone/app")
    c.team.log({"zit": "zone/app", "commit": tip, "tip": tip, "passed": True})
    assert _exit(cmd_zit, c.ports, c.team, SimpleNamespace(zone="app")) == 0
    output = capsys.readouterr().out
    assert output.index("zit app: PASS") < output.index("zone-push app: pushed")
    assert _refs(c)["refs/heads/zone/1.x/app"] == tip
    assert not c.tree.exists()
    assert c.team.wo_file("APP").with_suffix(".retired.json").exists()


@pytest.mark.parametrize("zones", [("app",), ("app", "web")], ids=["partial", "last"])
def test_cmd_zone_push_releases_closed_set_members(zone_push_case, tmp_path, zones):
    c = zone_push_case
    c.ports.history.wuji.zone_folder(c.repo, "web", tmp_path / "zwt/web")
    web = tmp_path / "wo/web/WEB"
    c.ports.history.wuji.request_folder(c.repo, "web", "rwt-WEB", web, ("web",))
    (web / "web/file").write_text("web work\n")
    c.ports.history.wuji.save(web, ("web/file",), "web work")
    c.team.save_wo({"wo": "WEB", "zone": "web", "workspace": "rwt-WEB", "bookmark": "zone/web",
                    "tree": str(web), "paths": ["web"]})
    assert tool_check(c.ports, c.team, web, "WEB", []) == 0
    for wo, zone in (("APP", "app"), ("WEB", "web")):
        assert _exit(cmd_join, c.ports, c.team, SimpleNamespace(wo=wo)) == 0
        tip = c.git(c.repo, "rev-parse", f"zone/{zone}")
        c.team.log({"zit": f"zone/{zone}", "commit": tip, "tip": tip, "passed": True})
    for wo in ("APP", "WEB"):
        rec = c.team.wo(wo)
        rec.update(partners=["partner"], v55_set="pair", merge_parents=["base", "partner"])
        c.team.save_wo(rec)
    sets_path = c.team.dir / SETS_FILE
    sets_path.write_text(json.dumps({"pair": {"named": "first", "members": [
        {"zone": "app", "wo": "APP"}, {"zone": "web", "wo": "WEB"}]}}))

    for zone in zones:
        assert _exit(cmd_zone_push, c.ports, c.team, SimpleNamespace(zone=zone)) == 0

    sets = json.loads(sets_path.read_text())
    if len(zones) == 1:
        members = {member["wo"]: member for member in sets["pair"]["members"]}
        assert members["APP"].get("outcome") == "released"
        assert "outcome" not in members["WEB"]
    else:
        assert "pair" not in sets
        retired_set = json.loads((c.team.dir / RETIRED_SETS_DIR / "pair.retired.json").read_text())
        assert {member["wo"]: member["outcome"] for member in retired_set["members"]} == {
            "APP": "released", "WEB": "released"}
    for wo in ("APP",) if len(zones) == 1 else ("APP", "WEB"):
        retired = json.loads(c.team.wo_file(wo).with_suffix(".retired.json").read_text())
        assert not {"partners", "v55_set", "merge_parents"} & retired.keys()
