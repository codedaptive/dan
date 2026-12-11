import importlib
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_v55_zit_carry")


@pytest.mark.parametrize(
    "zone,history,changed,carried",
    [
        pytest.param("app", "none", None, False, id="first-pass"),
        pytest.param("app", "pass", "docs/other.txt", True, id="outside-zone"),
        pytest.param("app", "pass", "app-other/file.txt", True, id="sibling-prefix"),
        pytest.param("app", "pass", "app/a.txt", False, id="inside-zone"),
        pytest.param("app", "failed", "docs/other.txt", False, id="last-zone-row-failed"),
        pytest.param("app", "none", "docs/other.txt", False, id="no-zone-row"),
        pytest.param("orc", "pass", "docs/other.txt", False, id="orc-whole-tree"),
    ],
)
def test_zit_carries_only_untouched_pass(tmp_path, monkeypatch, capsys, zone, history, changed, carried):
    with setup.v55_team(tmp_path, cl, land_extra='history = "ccwuji"\n') as team:
        repo = team.repo
        previous = setup.git_out(repo, "rev-parse", "HEAD")
        if changed:
            path = repo / changed
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("changed\n")
            setup.git_out(repo, "add", changed)
            setup.git_out(repo, "commit", "-qm", "change")
        tip = setup.git_out(repo, "rev-parse", "HEAD")
        setup.git_out(repo, "branch", f"zone/{zone}", tip)

        if history != "none":
            team.log({"zit": f"zone/{zone}", "commit": previous, "passed": True})
            if history == "failed":
                team.log({"zit": f"zone/{zone}", "commit": previous, "passed": False})
        team.log({"zit": "zone/other", "commit": previous, "passed": True})
        before = cl.read_landing_rows(team)

        run = Mock(return_value=True)
        monkeypatch.setattr(cl, "existing_zone_folder", Mock(return_value=repo))
        monkeypatch.setattr(cl, "zit_passes", run)
        monkeypatch.setattr(cl, "remove_joined", Mock())
        monkeypatch.setattr(cl.codeteam_jj, "zit_lock", Mock(side_effect=lambda *args: nullcontext()))
        monkeypatch.setattr(cl.codeteam_jj, "widen_folder", Mock(return_value=()))

        result = cl.cmd_zit(team, SimpleNamespace(zone=zone, fresh=False))
        output = capsys.readouterr().out
        assert result is None
        assert f"zit {zone}: PASS" in output
        if carried:
            assert run.call_count == 0
            assert any("carried" in line and previous in line for line in output.splitlines())
        else:
            run.assert_called_once_with(team, repo, zone)
            rows = cl.read_landing_rows(team)
            assert len(rows) == len(before) + 1
            assert {key: rows[-1].get(key) for key in ("zit", "commit", "passed")} == {
                "zit": f"zone/{zone}", "commit": tip, "passed": True,
            }
