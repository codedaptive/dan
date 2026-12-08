"""G4 runs ccjin and carries only its receipts on real jj zones."""
import importlib
import json
import os
from unittest.mock import patch

import pytest

setup = importlib.import_module("land-v55-g4-ccjin-setup")
sandbox = setup.sandbox
repository_seed = setup.repository_seed
pytestmark = setup.pytestmark


@pytest.mark.parametrize("scenario,ccjin,exit_code,manifest_edit,calls_expected", [
    ("receipts", True, 0, None, [["run", "app-zone"]]),
    ("stray", True, 0, None, [["run", "app-zone"]]),
    ("nested", True, 0, None, [["run", "app-zone"]]),
    ("glob-nested", True, 0, None, [["run", "app-zone"]]),
    ("run-exit-2", True, 3, None, [["run", "app-zone"]]),
    ("no-tests", True, 3, None, [["run", "app-zone"]]),
    ("failure", True, 3, None, [["run", "app-zone"]]),
    ("check-file-error", True, 3, None, []),
    ("no-zone-check", True, 0, None, []),
    ("non-ccjin", False, 0, None, []),
    ("owns", True, 0, ('path = "app"\nowns = ["app"]',
                       'path = "."\nowns = ["app"]\njin_checks = { zone = ["app-zone", "app-zone-2"] }'),
     [["run", "app-zone", "app-zone-2"]]),
    ("dot-no-ids", True, 0, ('path = "app"\nowns = ["app"]', 'path = "."'), []),
    ("folder-ids", True, 0, ('path = "app"\nowns = ["app"]',
                             'path = "app"\nowns = ["app"]\njin_checks = { zone = ["app-zone", "app-zone-2"] }'),
     [["run", "app-zone", "app-zone-2"]]),
], ids=["receipts", "left-out", "nested", "glob-nested", "run-exit-2", "no-tests", "failure", "check-file-error",
        "no-zone-check", "non-ccjin", "owns-ids", "dot-no-ids", "folder-ids"])
def test_zit_ccjin_receipts(sandbox, scenario, ccjin, exit_code, manifest_edit, calls_expected):
    box = sandbox
    log = setup.configure(box, scenario, ccjin)
    if ccjin:
        content = ('[[check]\n' if scenario == "check-file-error" else
                   '[[check]]\nid = "app-zone"\nlevel = "integration"\n' if scenario == "no-zone-check" else
                   '[[check]]\nid = "app-zone"\nlevel = "zone"\n')
        (box.repo / "app/jin.toml").write_text(content)
        if scenario in ("nested", "glob-nested"):
            (box.repo / "app/sub").mkdir()
            (box.repo / "app/sub/jin.toml").write_text('[[check]]\nid = "nested"\nlevel = "zone"\n')
            lane = 'path = "app/sub"' if scenario == "nested" else 'glob = "app/s*"'
            box.manifest.write_text(box.manifest.read_text().replace(
                '[land]\n', f'[[lanes]]\nname = "sub"\n{lane}\n[land]\n'))
        box.git("add", "app")
        box.git("commit", "-qm", "zone checks")
    if manifest_edit:
        box.manifest.write_text(box.manifest.read_text().replace(*manifest_edit))
    box.cut("setup")
    before = box.commit_id("zone/app")
    result = box.land("zit", "app", expected=exit_code)
    assert f'zit app: {"FAIL" if exit_code else "PASS"}' in result.stdout
    # zit asks `ccjin status` first; the receipts come from the other calls
    calls = [call for call in (json.loads(line) for line in log.read_text().splitlines())
             if call["argv"][0] != "status"] if log.exists() else []
    assert [call["argv"] for call in calls] == calls_expected
    assert all(call["cwd"] == str(box.team / "zwt/app") for call in calls)
    after = box.commit_id("zone/app")
    if not ccjin:
        assert after == before
        return
    rows = [json.loads(line) for line in (box.land_dir / "landed.log").read_text().splitlines()]
    row = next(row for row in rows if row.get("zit") == "zone/app")
    assert "merge" not in row
    if exit_code:
        assert after == before
        if scenario in ("run-exit-2", "no-tests", "check-file-error"):
            assert "zit app: could not start" in result.stdout
            assert row["ccjin"] == {"run-exit-2": 2, "no-tests": 4, "check-file-error": 127}[scenario]
            assert row["receipts"] is None
            if scenario == "check-file-error":
                assert "app/jin.toml" in result.stdout
        return
    if not calls_expected:
        assert after == before
        if ccjin:
            assert "zit app: no zone integration tests" in result.stdout
            assert row["ccjin"] is None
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


def test_root_zone_own_checks(sandbox):
    box = sandbox
    log = setup.configure(box, "root")
    box.manifest.write_text(box.manifest.read_text().replace(
        '[[lanes]]', 'orchestrator_jin_checks = { zone = ["root", "app"] }\n[[lanes]]', 1))
    for path, check in (("jin.toml", "root"), ("other/jin.toml", "other"),
                        ("app/jin.toml", "app"), ("lib/jin.toml", "lib")):
        (box.repo / path).write_text(f'[[check]]\nid = "{check}"\nlevel = "zone"\n')
    cl = setup.sets_setup.helpers.cl
    with patch.dict(os.environ, box.env, clear=True):
        team = cl.Team(str(box.manifest), create=True)
        assert cl.ccjin_zit(team, box.repo, "orc") == 0
    assert [json.loads(line)["argv"] for line in log.read_text().splitlines()] == [["run", "root", "app"]]


def test_set_g4_receipts_stay_on_each_zone_and_do_not_move_partner(sandbox):
    box = sandbox
    log = setup.configure(box, "set")
    for zone in ("app", "lib"):
        (box.repo / zone / "jin.toml").write_text(f'[[check]]\nid = "{zone}"\nlevel = "zone"\n')
    box.git("add", "app", "lib")
    box.git("commit", "-qm", "zone checks")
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
    # wo-cut and zit ask `ccjin status` first, from other folders; only the run carries the merge
    calls = [call for call in (json.loads(line) for line in log.read_text().splitlines())
             if call["argv"][0] != "status"]
    assert [call["argv"] for call in calls] == [["run", "app"]]
    assert all(call["lib"] == "lib change\n" for call in calls)
    rows = [json.loads(line) for line in (box.land_dir / "landed.log").read_text().splitlines()]
    row = next(row for row in rows if row.get("zit") == "zone/app")
    assert row.get("merge") == calls[0]["merge"]
    assert set(calls[0]["parents"]) == {app_before, lib_before}
    assert box.commit_id("zone/app-") == app_before
    assert box.jj("log", "--no-graph", "-r", "zone/app", "-T", "description").stdout.strip() == "receipts: G4"
    assert box.jj("file", "show", "-r", "zone/app", "lib/l.txt").stdout == "dependency\n"
    box.land("zit", "lib")
    assert box.commit_id("zone/lib-") == lib_before
    assert box.jj("log", "--no-graph", "-r", "zone/lib", "-T", "description").stdout.strip() == "receipts: G4"
    assert box.jj("file", "show", "-r", "zone/lib", "validation/jin/lib.json").stdout == "new\n"
    result = box.land("squash", "app", "-m", "app squash")
    assert "a partner zone moved" not in result.stderr
