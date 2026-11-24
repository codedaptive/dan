"""Conflict notices, lab and not, distinguish a work order in its integration run from landed work; the set goes
back either way."""
import importlib
import json
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_bounce_on_main")


@pytest.mark.parametrize("lab, cause, landed, present, absent", [
    pytest.param(True, "cause", None, ("conflicts with cause, in its integration run, not landed",),
                 ("on main", "already"), id="lab-in-run"),
    pytest.param(True, "older", {"hash": "X", "wos": ["older"], "range": "B..X"},
                 ("A/value", "older", "on main already", "merge main now (wo-pull w)"), (), id="lab-on-main"),
    pytest.param(False, "cause", None,
                 ("conflicts with cause, in its integration run, not landed", "merge landing (wo-pull w --landing)"),
                 ("not merge landing", "promoted"), id="team-in-run"),
    pytest.param(False, "older", {"hash": "X", "wos": ["older"], "range": "B..X"},
                 ("A/value", "older", "on landing already", "wo-pull w --landing"),
                 ("not merge landing", "promoted"), id="team-on-landing"),
])
def test_landing_conflict_notice(tmp_path, lab, cause, landed, present, absent):
    manifest = tmp_path / "team.toml"
    manifest.write_text(('mode = "lab"\n' if lab else "")
                        + f'repo = "{tmp_path / "repo"}"\nworktree_root = "{tmp_path / "team"}"\n'
                        'guard = "Kong"\n[[lanes]]\nname = "A"\npath = "A"\n'
                        '[land]\norchestrator = "Skippy"\n')
    team = cl.Team(manifest)
    team.notify = Mock()
    assert (team.lab and team.integration == "main") if lab else not team.lab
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
