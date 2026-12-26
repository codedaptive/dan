# codechi:test zit
import json
import subprocess
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.landing.folders.set_command import cmd_set
from dan.landing.land_files import SETS_FILE
from dan.model.release_result import ReleaseResult
from test_landing_sets import named_set_case


@pytest.fixture
def set_with_merges(named_set_case):
    ports, team, git = named_set_case
    base = git("rev-parse", "HEAD")
    tree = git("rev-parse", "HEAD^{tree}")
    app_tip = git("commit-tree", tree, "-p", base, "-m", "app partner")
    web_tip = git("commit-tree", tree, "-p", base, "-m", "web partner")
    folders = {}
    for zone, wo, tip in (("app", "APP", web_tip), ("web", "WEB", app_tip)):
        merge = git("commit-tree", tree, "-p", base, "-p", tip, "-m", "partner merge")
        folder = team.root / f"{zone}-request"
        git("worktree", "add", "-b", f"req/{zone}/rwt-{wo}", str(folder), merge)
        team.save_wo({"zone": zone, "wo": wo, "tree": str(folder), "workspace": f"rwt-{wo}",
                      "partners": ["web" if zone == "app" else "app"], "v55_set": "pair",
                      "merge_parents": [base, tip]})
        folders[wo] = folder
    ports.history.codeteam_ccwuji = lambda *args, **kwargs: {"base": "base", "partners": []}
    return ports, team, git, folders


@pytest.mark.parametrize("operation", ["end", "rename"], ids=["end-live", "rename-live"])
def test_set_refuses_to_release_live_lead(set_with_merges, capsys, operation):
    ports, team, git, folders = set_with_merges
    if operation == "rename":
        team.zones["api"] = []
        git("branch", "zone/api")
        team.save_wo({"wo": "API", "zone": "api"})
    args = SimpleNamespace(end=operation == "end", name="pair",
                           members=[] if operation == "end" else ["app:APP", "api:API"])
    sets_path = team.dir / SETS_FILE
    before_sets = sets_path.read_bytes()
    before_records = {wo: team.wo(wo) for wo in folders}
    before_heads = {wo: (git("-C", str(folder), "rev-parse", "HEAD"),
                         git("-C", str(folder), "rev-parse", "HEAD^@"))
                    for wo, folder in folders.items()}
    release = Mock(wraps=ports.history.release_folder)
    ports.history.release_folder = release
    nested = folders["WEB"] / "inside"
    nested.mkdir()
    lead = subprocess.Popen(["sleep", "600"], cwd=nested)
    try:
        code = 0
        try:
            cmd_set(ports, team, args)
        except SystemExit as error:
            code = error.code
        assert code == 5
        tokens = capsys.readouterr().err.split()
        assert "WEB" in tokens
        assert str(folders["WEB"]) in tokens
        assert f"{lead.pid})" in tokens
        assert sets_path.read_bytes() == before_sets
        assert {wo: team.wo(wo) for wo in folders} == before_records
        release.assert_not_called()
        assert {wo: (git("-C", str(folder), "rev-parse", "HEAD"),
                     git("-C", str(folder), "rev-parse", "HEAD^@"))
                for wo, folder in folders.items()} == before_heads
    finally:
        lead.kill()
        lead.wait()


@pytest.mark.parametrize("active", [True, False], ids=["hand-back-then-end", "end-no-lead"])
def test_set_end_after_lead_hands_back(set_with_merges, capsys, active):
    ports, team, _, folders = set_with_merges
    releases = []

    def release(tree):
        releases.append(tree)
        return ReleaseResult("released", "base", "f", "t")

    ports.history.release_folder = release
    args = SimpleNamespace(end=True, name="pair", members=[])
    if active:
        lead = subprocess.Popen(["sleep", "600"], cwd=folders["WEB"])
        try:
            code = 0
            try:
                cmd_set(ports, team, args)
            except SystemExit as error:
                code = error.code
            assert code == 5
            assert not releases
        finally:
            lead.kill()
            lead.wait()
    run = Mock(wraps=ports.proc.run)
    ports.proc.run = run
    cmd_set(ports, team, args)
    assert [call.args[0] for call in run.call_args_list if call.args[0][0] == "lsof"] == [
        ["lsof", "-a", "-d", "cwd", "-F", "pn"]
    ]
    assert "pair" not in json.loads((team.dir / SETS_FILE).read_text())
    assert (team.dir / "sets/pair.retired.json").exists()
    retired = json.loads((team.dir / "sets/pair.retired.json").read_text())
    assert {m["wo"]: m["outcome"] for m in retired["members"]} == {"APP": "released", "WEB": "released"}
    for wo in folders:
        assert not {"partners", "v55_set", "merge_parents"} & team.wo(wo).keys()
    assert set(releases) == {str(folder) for folder in folders.values()}
