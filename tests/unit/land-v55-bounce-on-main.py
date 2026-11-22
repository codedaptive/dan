"""Lab conflict notices and holds distinguish a running batch from landed work."""
import contextlib
import importlib
import json
from unittest.mock import Mock, patch

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_bounce_on_main")


def queue_pass(team):
    """One advance_queue pass that lands nothing: only its queue read and hold release run for real."""
    with contextlib.ExitStack() as stack:
        for name in ("prune_queue", "retry_zone_moves", "land_entry"):
            stack.enter_context(patch.object(cl, name))
        stack.enter_context(patch.object(cl, "queue_batch", create=True))
        stack.enter_context(patch.object(cl, "positions_hold", return_value=False))
        stack.enter_context(patch.object(cl, "Lock", side_effect=lambda team: contextlib.nullcontext()))
        cl.advance_queue(team)


@pytest.mark.parametrize("cause, landed, present, absent, held", [
    pytest.param("cause", None, ("conflicts with cause, in its integration run, not landed",),
                 ("on main already", "merge main"), True, id="in-run"),
    pytest.param("older", {"hash": "X", "wos": ["older"], "range": "B..X"},
                 ("A/value", "older", "on main already", "merge main now (wo-pull w)"),
                 (), False, id="on-main"),
])
def test_lab_landing_conflict(tmp_path, cause, landed, present, absent, held):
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
    cause_path = team.dir / "queue" / "cause.json"
    if held:
        cause_path.write_text(json.dumps({"wos": ["cause"], "wo": "cause", "tip": "C", "base": "B",
                                          "zones": ["A"], "queued": "now", "state": "waiting", "review": "land"}))
    else:
        (team.dir / "landed.log").write_text(json.dumps(landed) + "\n")

    assert cl.landing_conflict(team, p, [rec], ["A/value"], "w", [cause]) == cl.CONFLICT == 2
    text = team.notify.call_args.args[2]
    assert all(s in text for s in present), text
    assert all(s not in text for s in absent), text
    bounce = team.dir / "wo" / "w.bounce.txt"
    if held:
        assert p.exists() and json.loads(p.read_text()).get("hold")
        assert not bounce.exists()
        assert team.wo("w").get("queued")
        queue_pass(team)
        assert json.loads(p.read_text()).get("hold")
        cause_path.unlink()
        queue_pass(team)
        released = json.loads(p.read_text())
        assert not released.get("hold") and "held_for" not in released
    else:
        assert not p.exists()
        assert bounce.read_text() == "A/value\n"


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
