"""Stage 2 and recheck zone-test no-check outcomes."""
import importlib

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_stage2_no_check")
skip_zone = setup.skip_zone_fixture(cl)


@pytest.mark.parametrize("skip_zone,expected", [
    ((False, "exit 8"), True), ((True, "exit 8"), False),
    ((False, "echo 'zone-test: SKIPPED (no check at this level)'; exit 2"), True),
    ((True, "echo 'zone-test: SKIPPED (no check at this level)'; exit 2"), False),
], indirect=["skip_zone"], ids=["empty-exit8", "tests-exit8", "empty-verdict", "tests-verdict"])
def test_zit_passes_no_check(skip_zone, capsys, expected):
    team, tree = skip_zone
    assert cl.zit_passes(team, tree, "app") is expected
    if not expected:
        output = capsys.readouterr().out
        assert "app" in output and "app/tests/test_a.py" in output


@pytest.mark.parametrize("skip_zone,expected", [
    ((False, "exit 8"), "skipped"), ((True, "exit 8"), "fail"),
    ((False, "echo 'zone-test: SKIPPED (no check at this level)'; exit 2"), "skipped"),
    ((True, "echo 'zone-test: SKIPPED (no check at this level)'; exit 2"), "fail"),
], indirect=["skip_zone"], ids=["empty-exit8", "tests-exit8", "empty-verdict", "tests-verdict"])
def test_test_units_no_check(skip_zone, capsys, expected):
    team, tree = skip_zone
    rec = {"wo": "w", "zone": "app", "tree": str(tree)}
    try:
        cl.test_units(team, rec)
    except SystemExit as exc:
        code = exc.code
    else:
        code = None
    assert rec["stage2"][0]["result"] == expected
    assert code == (cl.GATE if expected == "fail" else None)
    if expected == "fail":
        output = capsys.readouterr().out
        assert "app" in output and "app/tests/test_a.py" in output


# Exit 8 only: with kinds on, zone-tool prints its own outer verdict after a lane command's output, so a SKIPPED line
# echoed from inside the lane command is not the last verdict (the verdict rows above cover step_outcome's reading).
@pytest.mark.parametrize("skip_zone,expected", [
    ((False, "exit 8"), "skipped"), ((True, "exit 8"), "fail"),
], indirect=["skip_zone"], ids=["empty-exit8", "tests-exit8"])
def test_prove_set_units_no_check(skip_zone, capsys, expected):
    team, tree = skip_zone
    team.m["env"]["CODETEAM_KINDS_BY_NAME"] = "1"
    team.m["lanes"][0]["test"] = team.m["land"]["test"]
    rec = {"wo": "w", "zone": "app", "tree": str(tree), "units_on_merge": True}
    try:
        cl.prove_set_units(team, [(rec, None)], [])
    except SystemExit as exc:
        code = exc.code
    else:
        code = None
    assert rec["stage2"][0]["result"] == expected
    assert code == (cl.GATE if expected == "fail" else None)
    if expected == "fail":
        output = capsys.readouterr().out
        assert "app" in output and "app/tests/test_a.py" in output


@pytest.mark.parametrize("skip_zone,expected", [
    ((False, "exit 8"), "skipped"), ((True, "exit 8"), "fail"),
    ((False, "echo 'zone-test: SKIPPED (no check at this level)'; exit 2"), "skipped"),
    ((True, "echo 'zone-test: SKIPPED (no check at this level)'; exit 2"), "fail"),
], indirect=["skip_zone"], ids=["empty-exit8", "tests-exit8", "empty-verdict", "tests-verdict"])
def test_recheck_result_no_check(skip_zone, expected):
    team, tree = skip_zone
    row = {"M": "merge", "wo": "w", "overlapping": [], "zones": ["app"]}
    result = cl.recheck_result(team, tree, row)
    assert result["tests"][0]["result"] == expected
