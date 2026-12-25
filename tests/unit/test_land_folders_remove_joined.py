# codechi:test zit
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.fakes.team import RequestTeam
from dan.landing.folders import join
from dan.landing.folders import retirement as folders_retirement
from dan.landing.folders import reviews as folders_reviews
from dan.model.process import Result
from dan.testing.landing_folders import folder_case
from dan.testing.landing_jobs import isolate

WARNING = "sync failed\npermission denied"


class TestJoinRemoval:
    @pytest.mark.parametrize(
        "name,status,warning,entries,expected_exit,expected_err",
        [
            ("join-warning", "joined", WARNING, (), 4,
             ["join-warning: zone folder sync failed: sync failed; permission denied"]),
            ("join-clean", "joined", None, (), None, []),
            ("move-warning", "moved", WARNING, (), 3,
             ["move-warning: zone folder sync failed: sync failed; permission denied"]),
            ("join-build", "joined", None, ("cargo-target", "DerivedData", ".build"), None, []),
        ],
        ids=["join-warning", "join-clean", "move-warning", "join-build"],
    )
    def test_join_keeps_folder(self, monkeypatch, capsys, name, status, warning, entries,
                               expected_exit, expected_err):
        ports = folder_case(now=lambda: "fixed-time", zone_set=lambda *args: None,
                            security_findings=lambda tree: [], hold_security_findings=lambda *args: nullcontext(),
                            raise_security_findings=Mock())
        ports.proc.programs["make"] = Mock(return_value=(0, Result(0)))
        ports.here = Path("/repo/bin")
        ports.files.ensure_folder("/repo/zone")
        ports.files.write_text("/repo/zone/zone.mk", "CLEAN_DIRS ?= cargo-target target .build DerivedData\n")
        team = RequestTeam(ports)
        team.m["land"] = {"enabled": True}
        tree = team.root / "wo" / "app" / name
        ports.files.ensure_folder(tree)
        for entry in entries:
            ports.files.ensure_folder(tree / entry)
            ports.files.write_text(tree / entry / "output", "build output")
        team.save_wo({"wo": name, "zone": "app", "tree": str(tree), "workspace": name, "bookmark": "zone/app"})
        monkeypatch.setattr(join, "require_tool_check", Mock(return_value={"tree": "tree", "own_diff": "a" * 64, "exit": 0}))
        monkeypatch.setattr(join, "carry_tool_check", Mock(return_value=None))
        ports.request_partners = Mock(return_value=[])
        ports.git = Mock(return_value=SimpleNamespace(stdout="boundary\n"))
        ports.proc.programs["git"] = lambda inv: (0, Result(0, str(tree).encode() if "--show-toplevel" in inv.argv else b""))
        ports.join_base = Mock(return_value={})
        ports.not_joined = Mock(return_value=False)
        ports.history.zit_lock = Mock(return_value=nullcontext())
        ports.history.join = Mock(return_value=SimpleNamespace(status=status, conflicts={}, warning=warning))

        ports.history.remove_folder = Mock(side_effect=lambda repo, workspace: ports.files.remove_tree(tree))
        exit_code = None
        try:
            join.cmd_join(ports, team, SimpleNamespace(wo=name))
        except SystemExit as exc:
            exit_code = exc.code
        output = capsys.readouterr()
        assert exit_code == expected_exit
        assert sorted(output.err.splitlines()) == sorted(expected_err)
        ports.history.remove_folder.assert_not_called()
        ports.proc.programs["make"].assert_not_called()
        assert ports.files.exists(tree)
        for entry in entries:
            assert ports.files.read_text(tree / entry / "output") == "build output"
        live = team.wo_file(name)
        assert ports.files.exists(live)
        assert not ports.files.exists(live.with_suffix(".retired.json"))
        if status == "joined":
            assert team.wo(name)["joined"] == "fixed-time"
            assert f"joined {name}: zone/app" in output.out.splitlines()
        else:
            assert "joined" not in team.wo(name)


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, join, 'git', 'now')
    isolate(monkeypatch, folders_retirement, 'now')
    isolate(monkeypatch, folders_reviews, 'hold_security_findings', 'now', 'security_findings')
