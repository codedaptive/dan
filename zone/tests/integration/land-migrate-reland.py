"""Migrate reland notices go to the work order's zone coordinator: the orchestrator for an orc work order."""
import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

ROOT = Path(__file__).resolve().parents[3]
loader = importlib.machinery.SourceFileLoader("cl_v55_orc", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def migrate_revert(tmp_path):
    def run(zone):
        records = {}
        team = SimpleNamespace(
            zones={"app": []},
            c=lambda key, default: {"orchestrator": "Orc-Custom"}.get(key, default),
            wo_file=lambda name: tmp_path / f"{name}.json",
            wo=lambda name: records[name].copy(),
            save_wo=Mock(side_effect=lambda rec: records.update({rec["wo"]: rec.copy()})),
            notify=Mock(),
            repo=str(tmp_path / "repo"),
            root=tmp_path,
            dir=tmp_path,
            integration="integration",
        )
        def cut_tree(team, zone, wo, staff_as_orc=False, record=None):
            team.save_wo({"wo": wo, "tree": str(tmp_path / "tree"), "zone": zone, **(record or {})})
        cut = Mock(side_effect=cut_tree)
        def git(repo, *args, **kwargs):
            if args == ("write-tree",):
                return SimpleNamespace(returncode=0, stdout="tree-before\n", stderr="")
            if args[:2] == ("rev-parse", "--git-path"):
                return SimpleNamespace(returncode=0, stdout=str(tmp_path / args[2]), stderr="")
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        with patch.multiple(
            cl,
            v2_layout=Mock(return_value=("exchange", "lane/", {"request": []}, [])),
            out=Mock(side_effect=lambda repo, *args: str(tmp_path / "git") if "--git-common-dir" in args else "exchange-sha"),
            exchange_reverts=Mock(return_value=[("revert-sha", zone, "1234567890abcdef")]),
            wo_cut_git=cut,
            git=Mock(side_effect=git),
        ):
            with pytest.raises(SystemExit) as exited:
                cl.cmd_migrate(team, SimpleNamespace(step="reverts"))
        assert exited.value.code == 0
        return team, cut

    return run


def test_orc_reland_notifies_configured_orchestrator(migrate_revert, tmp_path):
    team, cut = migrate_revert("orc")
    assert cut.call_count == 1
    assert cut.call_args.args == (team, "orc", "v2-reland-orc-1")
    assert cut.call_args.kwargs["staff_as_orc"] is True
    team.notify.assert_called_once_with(
        "Orc-Custom", "NOTE",
        f"v2-reland-orc-1: the work taken off exchange before the v5 move (1234567890) "
        f"is back in a work order tree, {tmp_path / 'tree'}, unfinished as it was. Finish it there and land it "
        "(codeteam-land land v2-reland-orc-1).",
    )


def test_real_zone_reland_notifies_its_coordinator(migrate_revert, tmp_path):
    team, cut = migrate_revert("app")
    assert cut.call_count == 1
    assert cut.call_args.args == (team, "app", "v2-reland-app-1")
    assert cut.call_args.kwargs["staff_as_orc"] is True
    team.notify.assert_called_once_with(
        "Coord-app", "NOTE",
        f"v2-reland-app-1: the work taken off exchange before the v5 move (1234567890) "
        f"is back in a work order tree, {tmp_path / 'tree'}, unfinished as it was. Finish it there and land it "
        "(codeteam-land land v2-reland-app-1).",
    )


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
