# codechi:test zit
import json
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.fakes.team import RequestTeam
from dan.landing.folders import join
from dan.landing.folders import retirement as folders_retirement
from dan.landing.folders import reviews as folders_reviews
from dan.landing.review.findings import all_findings
from dan.model.errors import JjError
from dan.model.process import Result
from dan.testing.landing_folders import folder_case
from dan.testing.landing_jobs import isolate

ERROR = "jj workspace remove exited 1: Error: Permission denied"
WARNING = "sync failed\npermission denied"


class TestJoinRemoval:
    @pytest.mark.parametrize(
        "name,status,warning,entries,refuse,expected_exit,expected_err,retired",
        [
            ("join-warning", "joined", WARNING, (), False, 4,
             ["join-warning: zone folder sync failed: sync failed; permission denied"], True),
            ("join-clean", "joined", None, (), False, None, [], True),
            ("move-warning", "moved", WARNING, (), False, 3,
             ["move-warning: zone folder sync failed: sync failed; permission denied"], False),
            ("join-build", "joined", None, ("cargo-target", "DerivedData", ".build"), False, None, [], True),
            ("join-refused", "joined", None, (), True, 6, [], False),
            ("clean-failed-refused", "joined", None, (), True, 6, [], False),
            ("join-refused-warning", "joined", WARNING, (), True, 6,
             ["join-refused-warning: zone folder sync failed: sync failed; permission denied"], False),
            ("clean-ran", "joined", None, (), False, None, [], True),
            ("clean-failed-still-removed", "joined", None, (), False, 8, [], True),
            ("clean-failed-sync-warning", "joined", WARNING, (), False, 8,
             ["clean-failed-sync-warning: zone folder sync failed: sync failed; permission denied"], True),
            ("still-there", "joined", None, (), False, 6, [], False),
        ],
        ids=["join-warning", "join-clean", "move-warning", "join-build", "join-refused", "clean-failed-refused",
             "join-refused-warning", "clean-ran", "clean-failed-still-removed", "clean-failed-sync-warning", "still-there"],
    )
    def test_join_removal(self, monkeypatch, capsys, name, status, warning, entries, refuse,
                          expected_exit, expected_err, retired):
        ports = folder_case(now=lambda: "fixed-time", zone_set=lambda *args: None,
                            security_findings=lambda tree: [], hold_security_findings=lambda *args: nullcontext(),
                            raise_security_findings=Mock())
        ports.here = Path("/repo/bin")
        ports.files.ensure_folder("/repo/zone")
        ports.files.write_text("/repo/zone/zone.mk", "CLEAN_DIRS ?= cargo-target target .build DerivedData\n")
        make_calls = []
        default_make = ports.proc.programs["make"]

        def make(call):
            make_calls.append((call.argv, call.cwd, ports.files.exists(call.cwd)))
            if name in ("clean-failed-still-removed", "clean-failed-sync-warning", "clean-failed-refused") and "clean" in call.argv:
                return 0, Result(7, b"", b"boom\nkept cargo-target\n")
            return default_make(call)

        ports.proc.programs["make"] = make
        team = RequestTeam(ports)
        ports.git_history.init(str(team.repo))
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
        ports.proc.programs["git"] = lambda _: (0, Result(0))
        ports.join_base = Mock(return_value={})
        ports.not_joined = Mock(return_value=False)
        ports.history.zit_lock = Mock(return_value=nullcontext())
        ports.history.join = Mock(return_value=SimpleNamespace(status=status, conflicts={}, warning=warning))

        def remove_folder(repo, folder, *, drop):
            assert (repo, folder, drop) == (team.repo, tree, True)
            if refuse or ports.files.entries(tree):
                raise JjError(ERROR)
            if name == "still-there":
                ports.files.write_text(tree / "keep.txt", "keep")
                return
            ports.files.remove_tree(tree)

        ports.history.wuji.remove = remove_folder
        exit_code = None
        try:
            join.cmd_join(ports, team, SimpleNamespace(wo=name))
        except SystemExit as exc:
            exit_code = exc.code
        output = capsys.readouterr()
        assert exit_code == expected_exit
        if name in ("clean-failed-still-removed", "clean-failed-sync-warning"):
            lines = output.out.splitlines()
            assert f"{name}: removed; make clean exited 7" in lines
            assert lines[lines.index(f"{name}: removed; make clean exited 7") + 1] == "boom; kept cargo-target"
            assert "boom" in output.err and f"make clean exited 7 in {tree}" in output.err
            for line in expected_err:
                assert line in output.err.splitlines()
        elif name == "clean-failed-refused":
            lines = output.out.splitlines()
            assert "clean-failed-refused: kept; make clean exited 7" in lines
            assert lines[lines.index("clean-failed-refused: kept; make clean exited 7") + 1] == "boom; kept cargo-target"
            assert "boom" in output.err and f"make clean exited 7 in {tree}" in output.err
        elif name != "still-there":
            assert sorted(output.err.splitlines()) == sorted(expected_err)
        if refuse:
            assert f"kept {name}: {ERROR}; folder-remove {name} removes it" in output.out.splitlines()
        if name == "still-there":
            assert f"kept still-there: {tree} is still there; folder-remove still-there removes it" in output.out.splitlines()
        if name in ("join-build", "clean-ran", "clean-failed-still-removed", "clean-failed-sync-warning"):
            assert make_calls == [(("make", "--no-print-directory", "clean", f"ZONE_ROOT={tree}"), str(tree), True)]
        findings = list(all_findings(team, ports=ports))
        assert len(findings) == int(refuse or name == "still-there")
        if refuse or name == "still-there":
            assert {key: findings[0][key] for key in ("state", "where", "zone", "by", "kind")} == {
                "state": "open", "where": str(tree), "zone": "app", "by": "kept-folder", "kind": "other"}
            (request,) = [text for _, kind, text in team.notifications if kind == "REQUEST"]
            assert f"folder-remove {name} --force" in request
            assert "--fixes" not in request
        live = team.wo_file(name)
        archived = live.with_suffix(".retired.json")
        assert ports.files.exists(archived) == retired
        assert ports.files.exists(live) != retired
        if retired:
            record = json.loads(ports.files.read_text(archived))
            assert record["removed_by"] == "join"
            assert record["joined"] == "fixed-time"
            assert not ports.files.exists(tree)
        elif status == "joined":
            assert team.wo(name)["joined"] == "fixed-time"
            assert ports.files.exists(tree)
        else:
            assert "joined" not in team.wo(name)
        if name == "clean-ran":
            assert not any("removed; make clean exited" in line for line in output.out.splitlines())
            assert json.loads(ports.files.read_text(archived))["clean"] == {"exit": 0}
        elif name in ("clean-failed-still-removed", "clean-failed-sync-warning"):
            assert json.loads(ports.files.read_text(archived))["clean"] == {"exit": 7}
        if status == "joined":
            assert f"joined {name}: zone/app" in output.out.splitlines()


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, join, 'git', 'now')
    isolate(monkeypatch, folders_retirement, 'now')
    isolate(monkeypatch, folders_reviews, 'hold_security_findings', 'now', 'security_findings')
