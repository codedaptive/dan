# codechi:test zit
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.fakes.team import RequestTeam
from dan.landing.folders import join, remove
from dan.landing.folders import retirement as folders_retirement
from dan.landing.folders import reviews as folders_reviews
from dan.landing.review.findings import all_findings
from dan.model.errors import JjError
from dan.model.process import Result
from dan.testing.landing_folders import folder_case
from dan.testing.landing_jobs import isolate
from dan.testing.wujiflow import history_store

WARNING = "sync failed\npermission denied"


class TestJoinRemoval:
    @pytest.mark.parametrize(
        "name,status,warning,entries,expected_exit",
        [
            ("join-warning", "joined", WARNING, (), 4),
            ("join-clean", "joined", None, (), None),
            ("move-warning", "moved", WARNING, (), 3),
            ("join-build", "joined", None, ("cargo-target", "DerivedData", ".build"), None),
            ("clean-failed-refused", "joined", None, (), None),
        ],
        ids=["join-warning", "join-clean", "move-warning", "join-build", "clean-failed-refused"],
    )
    def test_join_keeps_folder(self, monkeypatch, capsys, name, status, warning, entries, expected_exit):
        ports = folder_case(now=lambda: "fixed-time", zone_set=lambda *args: None,
                            security_findings=lambda tree: [], hold_security_findings=lambda *args: nullcontext(),
                            raise_security_findings=Mock())
        ports.here = Path("/repo/bin")
        ports.files.ensure_folder("/repo/zone")
        ports.files.write_text("/repo/zone/zone.mk", "CLEAN_DIRS ?= cargo-target target .build DerivedData\n")
        make_calls = []
        default_make = ports.proc.programs["make"]

        def make(call):
            make_calls.append(call.argv)
            if name == "clean-failed-refused":
                return 0, Result(7, b"", b"boom\nkept cargo-target\n")
            return default_make(call)

        ports.proc.programs["make"] = make
        team = RequestTeam(ports)
        ports.git_history.init(str(team.repo))
        tree = team.root / "wo" / "app" / name
        if name == "clean-failed-refused":
            wuji = history_store(ports.git_history, team.repo, {"app/a": "base"}, remote=False)
            ports.git_history.create_branch(str(team.repo), "zone/app", "main")
            wuji.initialize(team.repo, "main", "integration", {"app": ["app"]})
            wuji.request_folder(team.repo, "app", name, tree, ("app",))
        else:
            ports.files.ensure_folder(tree)
        for entry in entries:
            ports.files.ensure_folder(tree / entry)
            ports.files.write_text(tree / entry / "output", "build output")
        team.save_wo({"wo": name, "zone": "app", "tree": str(tree), "workspace": name, "bookmark": "zone/app"})
        monkeypatch.setattr(join, "require_tool_check", Mock(return_value={"tree": "tree", "own_diff": "a" * 64, "exit": 0}))
        monkeypatch.setattr(join, "carry_tool_check", Mock(return_value=None))
        ports.request_partners = Mock(return_value=[])
        ports.git = Mock(return_value=SimpleNamespace(stdout="boundary\n"))
        ports.proc.programs["git"] = lambda call: (0, Result(0, f"{tree}\n".encode())
                                                    if "--show-toplevel" in call.argv else Result(0))
        ports.join_base = Mock(return_value={})
        ports.not_joined = Mock(return_value=False)
        ports.history.zit_lock = Mock(return_value=nullcontext())
        ports.history.join = Mock(return_value=SimpleNamespace(status=status, conflicts={}, warning=warning))

        def remove_folder(repo, folder, *, drop=False):
            if name == "clean-failed-refused" or ports.files.entries(tree):
                raise JjError("permission denied")
            ports.files.remove_tree(tree)

        ports.history.wuji.remove = remove_folder
        exit_code = None
        try:
            join.cmd_join(ports, team, SimpleNamespace(wo=name))
        except SystemExit as exc:
            exit_code = exc.code
        output = capsys.readouterr()
        assert exit_code == expected_exit
        assert ports.files.is_dir(tree)
        live = team.wo_file(name)
        assert ports.files.exists(live)
        assert not ports.files.exists(live.with_suffix(".retired.json"))
        record = team.wo(name)
        assert "removed_by" not in record
        if status == "joined":
            assert record["joined"] == "fixed-time"
            assert f"joined {name}: zone/app" in output.out.splitlines()
        else:
            assert "joined" not in record
        assert not make_calls
        assert all(ports.files.read_text(tree / entry / "output") == "build output" for entry in entries)
        assert not list(all_findings(team, ports=ports))
        assert not any(line.startswith(f"kept {name}:") for line in output.out.splitlines())
        if warning:
            assert f"{name}: zone folder sync failed: sync failed; permission denied" in output.err.splitlines()
        if name == "clean-failed-refused":
            ports.files.ensure_folder(team.dir / "queue")
            with pytest.raises(SystemExit) as stopped:
                remove.cmd_folder_remove(ports, team, SimpleNamespace(wo=name, force=False, drop=False, reason=None))
            assert stopped.value.code == 1
            output = capsys.readouterr()
            assert f"{name}: kept; make clean exited 7" in output.out.splitlines()
            assert "boom; kept cargo-target" in output.out.splitlines()
            assert "permission denied" in output.err
            assert ports.files.is_dir(tree) and team.wo(name) == record
            assert not ports.files.exists(live.with_suffix(".retired.json"))


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, join, 'git', 'now')
    isolate(monkeypatch, remove, 'entry_path')
    isolate(monkeypatch, folders_retirement, 'now')
    isolate(monkeypatch, folders_reviews, 'hold_security_findings', 'now', 'security_findings')
