"""G4 runs ccjin and carries only its receipts on real jj zones."""
import importlib
import json

import pytest

setup = importlib.import_module("land-v55-g4-ccjin-setup")
sandbox = setup.sandbox
repository_seed = setup.repository_seed
pytestmark = setup.pytestmark


@pytest.mark.parametrize("scenario,ccjin,exit_code,manifest_edit,calls_expected", [
    ("receipts", True, 0, None, [["status", "--level", "zone", "app", "--json"], ["run", "--level", "zone", "app"]]),
    ("stray", True, 0, None, [["status", "--level", "zone", "app", "--json"], ["run", "--level", "zone", "app"]]),
    ("run-exit-2", True, 3, None, [["status", "--level", "zone", "app", "--json"], ["run", "--level", "zone", "app"]]),
    ("problems-empty", True, 3, None, [["status", "--level", "zone", "app", "--json"], ["run", "--level", "zone", "app"]]),
    ("problems-checks", True, 3, None, [["status", "--level", "zone", "app", "--json"], ["run", "--level", "zone", "app"]]),
    ("status-not-json", True, 3, None, [["status", "--level", "zone", "app", "--json"]]),
    ("status-error", True, 3, None, [["status", "--level", "zone", "app", "--json"]]),
    ("status-no-checks", True, 3, None, [["status", "--level", "zone", "app", "--json"]]),
    ("no-tests", True, 3, None, [["status", "--level", "zone", "app", "--json"], ["run", "--level", "zone", "app"]]),
    ("failure", True, 3, None, [["status", "--level", "zone", "app", "--json"], ["run", "--level", "zone", "app"]]),
    ("no-zone-check", True, 0, None, [["status", "--level", "zone", "app", "--json"]]),
    ("non-ccjin", False, 0, None, []),
    ("owns", True, 0, ('path = "app"\nowns = ["app"]',
                       'path = "."\nowns = ["app"]\njin_checks = { zone = ["app-zone", "app-zone-2"] }'),
     [["run", "app-zone", "app-zone-2"]]),
    ("dot-no-ids", True, 0, ('path = "app"\nowns = ["app"]', 'path = "."'), []),
    ("folder-ids", True, 0, ('path = "app"\nowns = ["app"]',
                             'path = "app"\nowns = ["app"]\njin_checks = { zone = ["app-zone", "app-zone-2"] }'),
     [["run", "app-zone", "app-zone-2"]]),
], ids=["receipts", "left-out", "run-exit-2", "problems-empty", "problems-checks", "status-not-json", "status-error", "status-no-checks", "no-tests", "failure", "no-zone-check", "non-ccjin", "owns-ids", "dot-no-ids",
        "folder-ids"])
def test_zit_ccjin_receipts(sandbox, scenario, ccjin, exit_code, manifest_edit, calls_expected):
    box = sandbox
    log = setup.configure(box, scenario, ccjin)
    if manifest_edit:
        box.manifest.write_text(box.manifest.read_text().replace(*manifest_edit))
    box.cut("setup")
    before = box.commit_id("zone/app")
    result = box.land("zit", "app", expected=exit_code)
    assert f'zit app: {"FAIL" if exit_code else "PASS"}' in result.stdout
    if not calls_expected:
        assert not log.exists()
        assert box.commit_id("zone/app") == before
        if ccjin:
            assert "zit app: no zone tests" in result.stdout
        return
    assert log.exists()
    calls = [json.loads(line) for line in log.read_text().splitlines()]
    assert [call["argv"] for call in calls] == calls_expected
    assert all(call["cwd"] == str(box.team / "zwt/app") for call in calls)
    after = box.commit_id("zone/app")
    rows = [json.loads(line) for line in (box.land_dir / "landed.log").read_text().splitlines()]
    row = next(row for row in rows if row.get("zit") == "zone/app")
    assert "merge" not in row
    if exit_code:
        assert after == before
        if scenario.startswith("problems"):
            assert row["ccjin"] == 2
            assert row["receipts"] is None
            assert "ccjin: bad check" in result.stdout
            assert "could not start" not in result.stdout
        if scenario.startswith("status-"):
            assert row["ccjin"] == 127
            assert row["receipts"] is None
            assert "could not start" in result.stdout
        return
    if scenario == "no-zone-check":
        assert "zit app: no zone tests" in result.stdout
        assert after == before
        assert row["ccjin"] is None
        assert row["receipts"] is None
        return
    assert after != before
    assert box.jj("log", "--no-graph", "-r", "zone/app", "-T", "description").stdout.strip() == "receipts: G4"
    assert box.commit_id("zone/app-") == before
    assert row["receipts"] == after
    assert row["left_out"] == (["app/stray.txt"] if scenario == "stray" else [])
    files = box.jj("file", "list", "-r", "zone/app").stdout.splitlines()
    assert "app/stray.txt" not in files
    assert box.jj("file", "show", "-r", "zone/app", "validation/jin/new.json").stdout == "new\n"
    if scenario == "receipts":
        assert box.git("diff", "--name-status", before, after).stdout.splitlines() == [
            "M\tvalidation/jin/keep.json", "A\tvalidation/jin/new.json", "D\tvalidation/jin/old.json"]
        assert box.jj("file", "show", "-r", "zone/app", "validation/jin/keep.json").stdout == "after\n"
        assert "validation/jin/old.json" not in files


def test_set_g4_receipts_stay_on_each_zone_and_do_not_move_partner(sandbox):
    box = sandbox
    log = setup.configure(box, "set")
    box.land("set", "S", "lib:wl", "app:wa")
    for zone, wo, path, content in (("app", "wa", "app/a.txt", "app change\n"),
                                    ("lib", "wl", "lib/l.txt", "lib change\n")):
        box.land("wo-cut", zone, wo)
        tree = box.team / "wo" / zone / wo
        (tree / path).write_text(content)
        box.jj("commit", "-m", wo, cwd=tree)
        box.land("join", wo, expected=3)
        box.land("join", wo)
    app_before = box.commit_id("zone/app")
    lib_before = box.commit_id("zone/lib")
    box.land("zit", "app")
    assert log.exists()
    calls = [json.loads(line) for line in log.read_text().splitlines()]
    assert [call["argv"] for call in calls] == [
        ["status", "--level", "zone", "app", "--json"], ["run", "--level", "zone", "app"]]
    assert all(call["lib"] == "lib change\n" for call in calls)
    rows = [json.loads(line) for line in (box.land_dir / "landed.log").read_text().splitlines()]
    row = next(row for row in rows if row.get("zit") == "zone/app")
    assert row.get("merge") == calls[1]["merge"]
    assert set(calls[1]["parents"]) == {app_before, lib_before}
    assert box.commit_id("zone/app-") == app_before
    assert box.jj("log", "--no-graph", "-r", "zone/app", "-T", "description").stdout.strip() == "receipts: G4"
    assert box.jj("file", "show", "-r", "zone/app", "lib/l.txt").stdout == "dependency\n"
    box.land("zit", "lib")
    assert box.commit_id("zone/lib-") == lib_before
    assert box.jj("log", "--no-graph", "-r", "zone/lib", "-T", "description").stdout.strip() == "receipts: G4"
    assert box.jj("file", "show", "-r", "zone/lib", "validation/jin/lib.json").stdout == "new\n"
    result = box.land("squash", "app", "-m", "app squash")
    assert "a partner zone moved" not in result.stderr
