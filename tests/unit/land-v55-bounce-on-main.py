"""Conflict notices, lab and not, name what the work order conflicts with by kind: landed work (a hashed landed.log
row), an earlier entry of the same batch in its integration run (the list share/codeteam_queue_batch.py's conflict
builds), or an earlier member of its own set (land_entry's list); the set goes back either way."""
import contextlib
import importlib
import json
import subprocess
from unittest.mock import Mock, patch

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_bounce_on_main")


def team_at(tmp_path, lab):
    manifest = tmp_path / "team.toml"
    manifest.write_text(('mode = "lab"\n' if lab else "")
                        + f'repo = "{tmp_path / "repo"}"\nworktree_root = "{tmp_path / "team"}"\n'
                        'guard = "Kong"\n[[lanes]]\nname = "A"\npath = "A"\n'
                        '[land]\norchestrator = "Skippy"\n')
    team = cl.Team(manifest)
    team.notify = Mock()
    return team


def assert_notice(text, present, absent):
    """Each present token is in the notice and no absent token is, compared lowercased: the notice capitalises its
    first step, so case must never let a refused step through."""
    lowered = text.lower()
    assert all(s.lower() in lowered for s in present), text
    assert all(s.lower() not in lowered for s in absent), text


@pytest.mark.parametrize("text, absent", [
    pytest.param("w did not land: conflict in A/value. Merge main now (wo-pull w).", ("merge main now",),
                 id="sentence-initial"),
    pytest.param("w did not land: conflict in A/value; MERGE LANDING NOW.", ("merge landing now",), id="upper"),
])
def test_assert_notice_refuses_any_case(text, absent):
    with pytest.raises(AssertionError):
        assert_notice(text, (), absent)


@pytest.mark.parametrize("lab, causes, landed, present, absent", [
    pytest.param(True, ["cause"], None, ("conflicts with cause, in its integration run, not landed",
                                          "until it lands or bounces", "merge main (wo-pull w)"),
                 ("on main", "already", "merge main now", "--landing"), id="lab-in-run"),
    pytest.param(True, ["older"], {"hash": "X", "wos": ["older"], "range": "B..X"},
                 ("A/value", "older", "on main already", "merge main now (wo-pull w)"),
                 ("until it lands", "--landing"), id="lab-on-main"),
    pytest.param(False, ["cause"], None,
                 ("conflicts with cause, in its integration run, not landed", "until it lands or bounces",
                  "merge landing (wo-pull w --landing)"),
                 ("not merge landing", "promoted", "merge landing now", "already"), id="team-in-run"),
    pytest.param(False, ["older"], {"hash": "X", "wos": ["older"], "range": "B..X"},
                 ("A/value", "older", "on landing already", "merge it now (wo-pull w --landing)"),
                 ("not merge landing", "promoted", "until it lands"), id="team-on-landing"),
    pytest.param(False, [], None,
                 ("conflict in A/value; no landed work order that changed these files is recorded: "
                  "merge landing now (wo-pull w --landing)",), ("already",), id="team-none-recorded"),
    pytest.param(True, [], None,
                 ("no landed work order that changed these files is recorded: merge main now (wo-pull w)",),
                 ("already", "--landing"), id="lab-none-recorded"),
])
def test_landing_conflict_notice(tmp_path, lab, causes, landed, present, absent):
    team = team_at(tmp_path, lab)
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

    assert cl.landing_conflict(team, p, [rec], ["A/value"], "w", causes) == cl.CONFLICT == 2
    text = team.notify.call_args.args[2]
    assert_notice(text, present, absent)
    assert not p.exists()
    assert (team.dir / "wo" / "w.bounce.txt").read_text() == "A/value\n"
    assert "queued" not in team.wo("w")


@pytest.mark.parametrize("w1_files, present, absent", [
    (["A/value"], ("w1, a member of its own set merged before it in this landing, not landed",
                   "merge w1's branch into this work order's tree", "run land again with the set"),
     ("already", "merge landing now", "wo-pull")),
    (["A/other"], ("no landed work order that changed these files is recorded",
                   "merge landing now (wo-pull w2 --landing)"),
     ("already", "of its own set")),
], ids=["overlap", "no-overlap"])
def test_land_entry_conflict_with_own_set(tmp_path, w1_files, present, absent):
    team = team_at(tmp_path, False)
    for wo, files in (("w1", w1_files), ("w2", ["A/value"])):
        team.save_wo({"wo": wo, "zone": "A", "branch": f"wo/A/{wo}", "tree": str(team.root / wo), "base": "base",
                      "tip": f"tip-{wo}", "files": files})
    p = team.dir / "queue" / "w1.json"
    p.write_text(json.dumps({"wo": "w1", "wos": ["w1", "w2"], "tip": "tip-w1", "base": "base", "zones": ["A"],
                             "review": "land", "state": "waiting", "tips": [["w1", "tip-w1"], ["w2", "tip-w2"]]}))
    with contextlib.ExitStack() as stack:
        stack.enter_context(patch.object(cl, "lane_branch_head", create=True,
                                         side_effect=lambda repo, branch: "tip-" + branch.rsplit("/", 1)[1]))
        for name, result in (("v54_orc_refusal", None), ("integration_holders", []), ("out", "landing-old"),
                             ("conflicting_landings", [])):
            stack.enter_context(patch.object(cl, name, return_value=result))
        stack.enter_context(patch.object(cl, "merge_landing_member",
                                         side_effect=[("merged-w1", []), (None, ["A/value"])]))
        stack.enter_context(patch.object(subprocess, "run", side_effect=AssertionError("unexpected subprocess")))
        assert cl.land_entry(team, p) == cl.CONFLICT
    texts = [call.args[2] for call in team.notify.call_args_list if call.args[2].startswith("w2 did not land")]
    assert len(texts) == 1, team.notify.call_args_list
    assert_notice(texts[0], present, absent)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
