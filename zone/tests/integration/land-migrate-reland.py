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
        team = SimpleNamespace(
            zones={"app": []},
            c=lambda key, default: {"orchestrator": "Orc-Custom"}.get(key, default),
            wo_file=lambda name: tmp_path / f"{name}.json",
            wo=lambda name: {"tree": str(tmp_path / "tree"), "zone": zone},
            save_wo=Mock(),
            notify=Mock(),
            repo=str(tmp_path / "repo"),
            root=tmp_path,
            dir=tmp_path,
            integration="integration",
        )
        cut = Mock()
        with patch.multiple(
            cl,
            v2_layout=Mock(return_value=("exchange", "lane/", {"request": []}, [])),
            out=Mock(side_effect=lambda repo, *args: str(tmp_path / "git") if "--git-common-dir" in args else "exchange-sha"),
            exchange_reverts=Mock(return_value=[("revert-sha", zone, "1234567890abcdef")]),
            wo_cut_git=cut,
            git=Mock(return_value=SimpleNamespace(returncode=0)),
        ):
            with pytest.raises(SystemExit) as exited:
                cl.cmd_migrate(team, SimpleNamespace(step="reverts"))
        assert exited.value.code == 0
        return team, cut

    return run


@pytest.mark.parametrize("zone, recipient, wo", [
    ("orc", "Orc-Custom", "v2-reland-orc-1"),
    ("app", "Coord-app", "v2-reland-app-1"),
], ids=["orchestrator", "zone-coordinator"])
def test_reland_notifies_coordinator(migrate_revert, tmp_path, zone, recipient, wo):
    team, cut = migrate_revert(zone)
    cut.assert_called_once_with(team, zone, wo, staff_as_orc=True)
    team.notify.assert_called_once()
    to, kind, text = team.notify.call_args.args
    assert (to, kind) == (recipient, "NOTE")
    assert wo in text
    assert "1234567890" in text
    assert str(tmp_path / "tree") in text
    assert "Finish it there and land it" in text
    assert f"codeteam-land land {wo}" in text


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
