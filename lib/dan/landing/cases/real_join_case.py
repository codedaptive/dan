import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.fakes.ccjin import Check, FakeJin
from dan.landing.checks.record import record_tool_check
from dan.landing.folders.ting_index import forget_folder, index_folder
from dan.program.landing import open_landing
from dan.program.wujiflow import workflow


def real_join_case(tmp_path, monkeypatch, addfinalizer, *, jin=0, partner=False, indexed=True, partner_test=False,
                   neighbour=False, feature=False, native_receipts=False):
    web_zone = partner or neighbour
    binary = shutil.which("ccwuji")
    if binary is None:
        pytest.fail("This test needs the real ccwuji on PATH")
    for key in tuple(os.environ):
        if key.startswith(("GIT_", "CODETEAM_")):
            monkeypatch.delenv(key)
    monkeypatch.setenv("GIT_AUTHOR_NAME", "Test")
    monkeypatch.setenv("GIT_AUTHOR_EMAIL", "test@example.invalid")
    monkeypatch.setenv("GIT_COMMITTER_NAME", "Test")
    monkeypatch.setenv("GIT_COMMITTER_EMAIL", "test@example.invalid")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("PATH", os.environ["PATH"])
    monkeypatch.delenv("MAKEFILES", raising=False)
    if feature:
        home = tmp_path / "home"
        home.mkdir()
        monkeypatch.setenv("HOME", str(home))
        monkeypatch.setenv("PYTHONDONTWRITEBYTECODE", "1")
        monkeypatch.setenv("PYTEST_DISABLE_PLUGIN_AUTOLOAD", "1")
        monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(tmp_path / "queue"))
        monkeypatch.setenv("CODETEAM_BUILDQ_IDLE_EXIT", "5")
        launcher = tmp_path / "start-runner"
        runner = Path(__file__).resolve().parents[4] / "bin/codeteam-buildq"
        launcher.write_text(f"#!{sys.executable}\nimport subprocess\n"
                            f"subprocess.Popen([{str(runner)!r}], start_new_session=True, "
                            f"stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)\n")
        launcher.chmod(0o755)
        monkeypatch.setenv("CODETEAM_BUILDQ_LAUNCH", str(launcher))
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(cwd, *args):
        return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()

    git(repo, "init", "-b", "main")
    git(repo, "config", "user.name", "Test")
    git(repo, "config", "user.email", "test@example.invalid")
    (repo / "app").mkdir()
    (repo / "app/__init__.py").write_text("")
    (repo / "app/zone.py").write_text("def zone():\n    return 1\n")
    (repo / "app/own.py").write_text("from app.zone import zone\n\ndef own():\n    return zone()\n")
    (repo / "app/test_own.py").write_text(
        "from app.own import own\nfrom app.zone import zone\n\ndef test_own():\n    assert own() == zone()\n")
    if web_zone:
        (repo / "web").mkdir()
        (repo / "web/partner.py").write_text("def partner():\n    return 1\n")
    if partner_test:
        (repo / "app/test_partner.py").write_text(
            "from web.partner import partner\n\ndef test_partner():\n    assert partner() == 2\n")
    if feature:
        for zone in ("app", "web", "db", "worker", "docs"):
            tests = repo / zone / "tests/integration"
            tests.mkdir(parents=True)
            (tests / "test_scratch.py").write_text(
                "from pathlib import Path\n\ndef test_scratch():\n"
                "    assert (Path(__file__).resolve().parents[2] / 'base.txt').read_text() == 'base\\n'\n")
            (repo / zone / "base.txt").write_text("base\n")
        record = f'\t@echo "$(DIR)" >> "{tmp_path / "make-runs"}"\n'
        clean = f'clean:\n\t@test ! -e "{tmp_path / "fail-clean"}"\n'
        if native_receipts:
            source = Path(__file__).resolve().parents[4]
            recipe = (f"ZONE_TOOL := {source / 'bin/zone-tool'}\nZONE_JOB_WAIT := 0\nCLASS := full\n"
                      f"include {source / 'zone/zone.mk'}\n"
                      f".PHONY: record-run test-one clean\nzone-test-one: record-run\nrecord-run:\n{record}"
                      f'test-one:\n\t@"$(ZONE_TOOL)" test-one "$(DIR)"\n{clean}')
        else:
            recipe = f'zone-test-one:\n{record}\t@"{sys.executable}" -m pytest -q -p no:cacheprovider "$(DIR)"\n{clean}'
        (repo / "Makefile").write_text(recipe)
    git(repo, "add", ".")
    git(repo, "commit", "-m", "base")
    old = git(repo, "rev-parse", "HEAD")
    if feature:
        git(repo, "branch", "integration", "main")
    remote = tmp_path / "origin.git"
    git(tmp_path, "init", "--bare", str(remote))
    git(repo, "remote", "add", "origin", str(remote))
    git(repo, "push", "origin", "main")
    manifest = tmp_path / "team.toml"
    extra_zones = ("web", "db", "worker", "docs") if feature else (("web",) if web_zone else ())
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path}"\nbase = "main"\n'
                        f'[land]\nenabled = true\njin = {jin}\ntest_globs = ["test_*.py"]\n'
                        + (f'zone_remote = "{remote}"\nroot_files = ["Makefile"]\n'
                           'test = "make --no-print-directory zone-test-one DIR={dir}"\ncheck = ""\n'
                           if feature else '')
                        + ''.join(f'[[lanes]]\nname = "{zone}"\npath = "{zone}"\ndeps = []\n'
                                  for zone in ("app", *extra_zones)))
    ports = open_landing(Path(__file__).resolve().parents[4] / "bin")
    ports.history = workflow(proc=ports.proc, files=ports.files, clock=ports.clock, binary=binary)
    if not feature:
        ports.jin = FakeJin(ports.clock, {"own": Check((), lambda _: True)})
    team = ports.team(manifest)
    if feature:
        from dan.landing.main.cli import main

        def command(*args):
            return main(lambda: ports, [str(manifest), *args])

        def change(zone, wo):
            tree = tmp_path / "wo" / zone / wo
            path = f"{zone}/{wo}.{'md' if zone == 'docs' else 'py'}"
            (tree / path).write_text(f"{wo} change\n" if zone == "docs" else f"value = '{wo}'\n")
            ports.history.wuji.save(tree, (path,), f"{wo} change")
            record_tool_check(ports, team, tree, wo, [], 0)
            return tree

        return SimpleNamespace(repo=repo, git=git, ports=ports, team=team, old=old, manifest=manifest,
                               remote=remote, command=command, change=change)
    zones = {zone: [zone] for zone in ("app", *extra_zones)}
    ports.history.wuji.initialize(repo, "main", "integration", zones)
    ports.history.wuji.zone_folder(repo, "app", tmp_path / "zwt/app")
    web = tmp_path / "zwt/web"
    if web_zone:
        ports.history.wuji.zone_folder(repo, "web", web)
    if partner:
        (web / "web/partner.py").write_text("def partner():\n    return 2\n")
        git(web, "add", "web/partner.py")
        git(web, "commit", "-m", "partner change")
    tree = tmp_path / "wo/app/rwt-R"
    ports.history.wuji.request_folder(repo, "app", "rwt-R", tree, ("app", "web") if partner_test else ("app",),
                                      partners=("web",) if partner else ())
    (tree / "app/own.py").write_text("from app.zone import zone\n\ndef own():\n    return zone() + 10\n")
    ports.history.wuji.save(tree, ("app/own.py",), "request change")
    team.save_wo({"wo": "R", "zone": "app", "workspace": "rwt-R", "bookmark": "zone/app",
                  "tree": str(tree), "zone_boundary": old, "paths": ["app"]})
    if partner:
        (team.dir / "v55-sets.json").write_text(json.dumps({"set1": {"members": [
            {"zone": "app", "wo": "R"}, {"zone": "web", "wo": "W"},
        ]}}))
        assert [p["zone"] for p in ports.history.wuji.status(tree)["partners"]] == ["web"]
    record_tool_check(ports, team, tree, "R", [], 0)
    checks = team.dir / "checks/R.jsonl"
    original = json.loads(checks.read_text().splitlines()[0])
    if indexed:
        addfinalizer(lambda: forget_folder(ports, tree))
        index_folder(ports, tree)
    return SimpleNamespace(repo=repo, web=web, tree=tree, git=git, ports=ports, team=team, old=old,
                           checks=checks, original=original)
