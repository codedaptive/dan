"""Lab conflict notices distinguish a work order in its integration run from landed work; the set goes back either way."""
import importlib
import json
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_bounce_on_main")


@pytest.mark.parametrize("cause, landed, present, absent", [
    pytest.param("cause", None, ("conflicts with cause, in its integration run, not landed",),
                 ("on main", "already"), id="in-run"),
    pytest.param("older", {"hash": "X", "wos": ["older"], "range": "B..X"},
                 ("A/value", "older", "on main already", "merge main now (wo-pull w)"), (), id="on-main"),
])
def test_lab_landing_conflict(tmp_path, cause, landed, present, absent):
    manifest = tmp_path / "lab.toml"
    manifest.write_text(f'mode = "lab"\nrepo = "{tmp_path / "repo"}"\nworktree_root = "{tmp_path / "team"}"\n'
                        'guard = "Kong"\n[[lanes]]\nname = "A"\npath = "A"\n'
                        '[land]\norchestrator = "Skippy"\n')
    team = cl.Team(manifest)
    team.notify = Mock()
    assert team.lab and team.integration == "main"
    tree = team.root / "w"
    tree.mkdir(parents=True)
    rec = {"wo": "w", "zone": "A", "tree": str(tree), "branch": "wo/A/w", "base": "B", "tip": "T",
           "files": ["A/value"], "queued": "2026-11-10T12:00:00+00:00"}
    team.save_wo(rec)
    p = team.dir / "queue" / "w.json"
    p.write_text(json.dumps({"wos": ["w"], "wo": "w", "tip": "T", "base": "B", "zones": ["A"],
                             "queued": "now", "state": "waiting", "review": "land"}))
    if landed:
        (team.dir / "landed.log").write_text(json.dumps(landed) + "\n")

    assert cl.landing_conflict(team, p, [rec], ["A/value"], "w", [cause]) == cl.CONFLICT == 2
    text = team.notify.call_args.args[2]
    assert all(s in text for s in present), text
    assert all(s not in text for s in absent), text
    assert not p.exists()
    assert (team.dir / "wo" / "w.bounce.txt").read_text() == "A/value\n"
    assert "queued" not in team.wo("w")


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
