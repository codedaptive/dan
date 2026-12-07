"""A zit whose covered tip files are too many for one `jj sparse set` argument list."""
import importlib
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_v55_narrow_arg_limit")


@pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration", reason="zone integration only")
@pytest.mark.skipif(not Path("/opt/homebrew/bin/jj").is_file(), reason="jj is not installed")
def test_zit_narrows_large_covered_tip(tmp_path, monkeypatch, capsys):
    ticket = os.environ.get("CODETEAM_BUILDQ_TICKET")
    with setup.v55_team(tmp_path, cl) as team:
        if ticket:
            monkeypatch.setenv("CODETEAM_BUILDQ_TICKET", ticket)
        monkeypatch.delenv("PYTEST_ADDOPTS", raising=False)
        # 1,300 paths of about 816 characters: one `jj sparse set` carrying all 1,300 `--remove` pairs (about 1.06 MB
        # of path bytes) is past macOS's 1 MB ARG_MAX.
        long_dir = Path("outside")
        for component in "abcd":
            long_dir /= component * 190
        names = [f"{i:04d}" + "x" * 40 for i in range(1300)]
        last = str(long_dir / names[-1])
        team, seen = setup.covers_team(cl, team, tmp_path, monkeypatch, True, ["outside"], {last: True})
        (team.repo / long_dir).mkdir(parents=True)
        for name in names:
            (team.repo / long_dir / name).write_text("x")
        setup.git_out(team.repo, "add", ".")
        setup.git_out(team.repo, "commit", "-qm", "large covered tip")
        setup.git_out(team.repo, "branch", "-f", "integration", "HEAD")
        setup.git_out(team.repo, "branch", "-f", "landing", "HEAD")
        cl.cmd_wo_cut(team, SimpleNamespace(zone="app", wo="narrow", paths=None, staff_as_orc=False))
        request = Path(team.wo("narrow")["tree"])
        cfg = cl.jj_config(team)
        (request / "app/a.txt").write_text("joined change\n")
        cl.codeteam_jj._jj(["commit", "-m", "app change"], request, cfg, None)
        cl.cmd_join(team, SimpleNamespace(wo="narrow"))
        folder = team.root / "zwt/app"
        before = cl.codeteam_jj._jj(["sparse", "list"], folder, cfg, None).stdout
        assert not (folder / last).exists()
        # Shared's widen takes the whole list in one call; it stands in here, batched, so the narrow is reached.
        # Remove this stand-in when shared's widen_folder batches its --add.
        widen = cl.codeteam_jj.widen_folder

        def batched_widen(folder, paths, *, config, run=None):
            return tuple(path for start in range(0, len(paths), 500)
                         for path in widen(folder, paths[start:start + 500], config=config, run=run))

        monkeypatch.setattr(cl.codeteam_jj, "widen_folder", batched_widen)
        capsys.readouterr()
        cl.cmd_zit(team, SimpleNamespace(zone="app"))
        assert capsys.readouterr().out.endswith("zit app: PASS\n")
        assert json.loads(seen.read_text()) == {last: True}
        assert cl.codeteam_jj._jj(["sparse", "list"], folder, cfg, None).stdout == before
        assert not (folder / last).exists()
