#!/opt/homebrew/bin/python3 -u
"""Landing gives a zone from a manifest glob the reference docs zone-docs.json names for its folder, as the zone guard
does (moot #3924, 2026-11-12: mootx01 is apps/* and INSTALLER_INTERFACE.md is its by zone-docs.json, but landing built
its walls with an empty zone and refused the doc).
Zone integration (rule 11; codeteam-jj Nagatha via #4574, D543): codeteam-land's guard_walls with the real
lane_walls, both the zone lane's files, on real temp files; and g1_outside_walls' drop of a generated file whose
input the same change edits (SPEC v5.5 §18) unless the manifest's orchestrator_owns names it; and ccjin receipts under
validation/jin/ crossing the walls (SPEC v5.5 §18 step 3); and orc's walls for a docs-stamp cut's own recorded
documents (test_orc_walls_docs_stamp, real git). Stage 2 checks partner merges against member walls, and
Stage 3 reviews each member's own commits in a real Git landing set. The file is over 150 lines to keep the Stage 2
walls tests with the partner-rule rows that share partner_repo."""
import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

_loader = importlib.machinery.SourceFileLoader("land_v55_walls_setup", str(Path(__file__).with_name("land-v55-setup.py")))
setup = importlib.util.module_from_spec(importlib.util.spec_from_loader(_loader.name, _loader))
_loader.exec_module(setup)

pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
                                reason="integration group only; run with CODETEAM_TEST_GROUP=integration")

ROOT = Path(__file__).resolve().parents[3]
cl = setup.load_entry("cl_glob_walls")

DOCS = ("docs/reference/INSTALLER_INTERFACE.md", "docs/_public/reference/INSTALLER_INTERFACE.md")


def team(d, lanes, zones):
    root = Path(d)
    (root / "team").mkdir()
    (root / "team" / "team.json").write_text(json.dumps({"lanes": {}}))
    manifest = root / "t.toml"
    manifest.write_text("")
    return SimpleNamespace(m={"lanes": lanes}, zones=zones, root=root, manifest=manifest)


def zone_docs(home, mapping):
    """codeteam_home with its own zone/zone-docs.json, so the test does not depend on the repo's map."""
    home = Path(home)
    (home / "zone").mkdir()
    (home / "zone" / "zone-docs.json").write_text(json.dumps(mapping))
    (home / "share").symlink_to(ROOT / "share")
    return home


def test_a_glob_zone_owns_the_docs_zone_docs_names_for_its_folder():
    with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as h:
        home = zone_docs(h, {"INSTALLER": "apps/mootx01"})
        with patch.object(cl, "HERE", home / "bin"):
            t = team(d, [{"glob": "apps/*", "role": "zone"}],
                     {"mootx01": ["apps/mootx01"], "moot-mgr": ["apps/moot-mgr"]})
            walls = cl.guard_walls(t, "mootx01")
            assert walls is not None
            assert walls.zone == "apps/mootx01", walls.zone
            for f in DOCS:
                assert walls.owns_doc(f), f
            assert not any(cl.guard_walls(t, "moot-mgr").owns_doc(f) for f in DOCS)


def test_a_named_lane_keeps_its_own_path():
    with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as h:
        home = zone_docs(h, {"INSTALLER": "apps/mootx01"})
        with patch.object(cl, "HERE", home / "bin"):
            t = team(d, [{"name": "tooling", "path": ".", "owns": ["tools"], "role": "zone"}], {"tooling": ["tools"]})
            assert cl.guard_walls(t, "tooling").zone == "."


def test_the_walls_landing_reads_allow_a_root_lock_unless_the_orchestrator_owns_it():
    """Orc-Moot #4568, D540: check_work_order asks these walls whether a lock file may land with a zone's change."""
    with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as h:
        home = zone_docs(h, {})
        with patch.object(cl, "HERE", home / "bin"):
            t = team(d, [{"glob": "apps/*", "role": "zone"}], {"mootx01": ["apps/mootx01"]})
            assert cl.guard_walls(t, "mootx01").lockfile("Cargo.lock")
            t.manifest.write_text('orchestrator_owns = ["Cargo.lock"]\n')
            walls = cl.guard_walls(t, "mootx01")
            assert (walls.lockfile("Cargo.lock"), walls.lockfile("apps/mootx01/Cargo.lock")) == (False, True)


@pytest.mark.parametrize(
    "record, messages, files, expected",
    [
        pytest.param(
            {"wo": "docs-stamp-2026-12-11-1", "zone": "orc", "made_by": "codeteam-land",
             "stamp_docs": ["A/docs/guide.md", "A/docs/guide_CHANGELOG.md"]},
            ["stamp\n\nMade-By: codeteam-land"],
            ["A/docs/guide.md", "A/docs/guide_CHANGELOG.md"], [], id="stamp-passes"),
        pytest.param(
            {"wo": "work", "zone": "orc"}, ["work"],
            ["A/docs/guide.md", "A/docs/guide_CHANGELOG.md"],
            ["A/docs/guide.md", "A/docs/guide_CHANGELOG.md"], id="ordinary-request-refused"),
        pytest.param(
            {"wo": "docs-stamp-2026-12-11-1", "zone": "orc", "made_by": "codeteam-land",
             "stamp_docs": ["A/docs/guide.md", "A/docs/guide_CHANGELOG.md"]},
            ["stamp\n\nMade-By: codeteam-land"],
            ["A/docs/guide.md", "A/docs/guide_CHANGELOG.md", "A/Sources/a.swift"],
            ["A/Sources/a.swift"], id="stamp-other-file-refused"),
        pytest.param(
            {"wo": "revert-work", "zone": "orc", "made_by": "codeteam-land",
             "stamp_docs": ["A/docs/guide.md", "A/docs/guide_CHANGELOG.md"]},
            ["revert\n\nMade-By: codeteam-land"],
            ["A/docs/guide.md", "A/docs/guide_CHANGELOG.md"],
            ["A/docs/guide.md", "A/docs/guide_CHANGELOG.md"], id="revert-refused"),
        pytest.param(
            {"wo": "docs-stamp-2026-12-11-1", "zone": "orc", "made_by": "codeteam-land",
             "stamp_docs": ["A/docs/guide.md", "A/docs/guide_CHANGELOG.md"]},
            ["stamp\n\nMade-By: codeteam-land", "missing trailer"],
            ["A/docs/guide.md", "A/docs/guide_CHANGELOG.md"],
            ["A/docs/guide.md", "A/docs/guide_CHANGELOG.md"], id="trailer-missing-refused"),
    ],
)
def test_orc_walls_docs_stamp(tmp_path, record, messages, files, expected):
    repo = tmp_path / "repo"
    (repo / "A/docs").mkdir(parents=True)
    (repo / "A/Sources").mkdir()
    for path in ("A/Package.swift", "A/docs/guide.md", "A/docs/guide_CHANGELOG.md", "A/Sources/a.swift"):
        (repo / path).write_text("")
    setup.git_out(repo, "init", "-q", "-b", "main")
    setup.git_out(repo, "add", "A")
    setup.git_out(repo, "commit", "-qm", "base")
    setup.git_out(repo, "branch", "landing")
    setup.git_out(repo, "branch", "integration")
    for message in messages:
        setup.git_out(repo, "commit", "--allow-empty", "-qm", message)
    record["tree"] = str(repo)
    t = SimpleNamespace(repo=repo, landing="landing", integration="integration")
    assert cl.outside_walls(t, record, files) == expected


@pytest.mark.parametrize(
    "files, orchestrator_owns, lane_shared, expected",
    [
        pytest.param(["src/input.toml", "dist/output.json"], [], [], [], id="input-and-generated"),
        pytest.param(["dist/output.json"], [], [], ["dist/output.json"], id="generated-alone"),
        pytest.param(["src/input.toml", "dist/output.json"], ["dist/output.json"], [],
                     ["dist/output.json"], id="orchestrator-owned"),
        pytest.param(["src/input.toml", "dist/output.json", "other/file.py"], [], [], ["other/file.py"],
                     id="other-outside"),
        pytest.param(["Cargo.toml"], [], ["Cargo.toml"], [], id="lane-shared"),
    ],
)
def test_g1_outside_walls_generated_crossing(tmp_path, files, orchestrator_owns, lane_shared, expected):
    root = tmp_path / "root"
    home = tmp_path / "home"
    root.mkdir()
    home.mkdir()
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    zone_docs(home, {})
    t = team(root, [{"name": "tooling", "path": "src", "owns": ["src"], "role": "zone"}],
             {"tooling": ["src"]})
    t.c = lambda key, default: default
    t.manifest.write_text(
        f"orchestrator_owns = {json.dumps(orchestrator_owns)}\n"
        f"lane_shared = {json.dumps(lane_shared)}\n"
        '[land]\ngenerated = { "dist/*.json" = ["src/*.toml"] }\n'
    )
    with patch.object(cl, "HERE", home / "bin"):
        assert cl.g1_outside_walls(t, {"zone": "tooling", "tree": str(root)}, files) == expected


@pytest.mark.parametrize(
    "case",
    [
        pytest.param("hand-written", id="hand-written"),
        pytest.param("wrong-name", id="receipt-with-wrong-name"),
        pytest.param("bad-signature", id="bad-signature"),
        pytest.param("receipt-and-tests", id="receipt-and-tests"),
        pytest.param("removed-receipt", id="removed-receipt-with-replacement"),
        pytest.param("removed-without-replacement", id="removed-receipt-without-replacement"),
        pytest.param("removed-tests-list", id="removed-tests-list-with-receipt"),
        pytest.param("removed-tests-list-without-receipt", id="removed-tests-list-without-receipt"),
        pytest.param("removed-non-receipt", id="removed-non-receipt"),
        pytest.param("stale-receipt", id="stale-receipt"),
        pytest.param("mixed-case-receipt-and-tests", id="mixed-case-receipt-and-tests"),
        pytest.param("mixed-case-stale-receipt", id="mixed-case-stale-receipt"),
        pytest.param("unnamed-tests-list", id="tests-list-no-receipt-names"),
        pytest.param("earlier-tests-list", id="tests-list-earlier-receipt-names"),
    ],
)
def test_g1_outside_walls_ccjin_receipts(tmp_path, case):
    root = tmp_path / "root"
    home = tmp_path / "home"
    root.mkdir()
    home.mkdir()
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run(["git", "-C", str(root), "config", "user.name", "Test User"], check=True)
    subprocess.run(["git", "-C", str(root), "config", "user.email", "test@example.invalid"], check=True)
    (root / "src").mkdir()
    (root / "src" / "x.txt").write_text("input\n")
    check_id = "A-Check" if case.startswith("mixed-case-") else "a-check"
    if case == "earlier-tests-list":
        (root / ".gitignore").write_text("__pycache__/\n")
        (root / "src" / "test_x.py").write_text("def test_one(): assert True\n")
        (root / "jin.toml").write_text(
            f'[[check]]\nid = "{check_id}"\nlevel = "unit"\ncovers = ["src"]\n'
            f'run = [{json.dumps(str(Path(sys.executable).with_name("python3")))}, "-m", "pytest", "-p", "no:cacheprovider", "--rootdir=.", "src"]\n'
        )
        subprocess.run(["git", "-C", str(root), "add", ".gitignore", "src/test_x.py"], check=True)
    else:
        (root / "jin.toml").write_text(
            f'[[check]]\nid = "{check_id}"\nkind = "command"\nlevel = "unit"\n'
            'covers = ["src"]\nrun = ["bash", "-c", "test -f src/x.txt"]\n'
        )
    subprocess.run(["git", "-C", str(root), "add", "jin.toml", "src/x.txt"], check=True)
    subprocess.run(["git", "-C", str(root), "commit", "-qm", "test input"], check=True)
    env = {**os.environ, "CODETEAM_MANIFEST": ""}
    subprocess.run(["ccjin", "init", "--no-learn", "--json"], cwd=root, env=env, check=True, capture_output=True)
    subprocess.run(["ccjin", "run", check_id, "--json"], cwd=root, env=env, check=True, capture_output=True)
    receipt_dir = next((root / "validation" / "jin").glob("*/tests-*.txt")).parent
    receipt = next(receipt_dir.glob("*.json"))
    tests = next(receipt_dir.glob("tests-*.txt"))
    receipt_path = str(receipt.relative_to(root))
    tests_path = str(tests.relative_to(root))
    handwritten = str(receipt_dir.relative_to(root) / "notes.txt")
    wrong_name = str(receipt_dir.relative_to(root) / "0123456789abcdef.json")
    removed = str(receipt_dir.relative_to(root) / "fedcba9876543210.json")
    removed_tests = str(receipt_dir.relative_to(root) / "tests-fedcba9876543210.txt")
    (root / handwritten).write_text("not a receipt\n")
    if case == "wrong-name":
        # ccjin refuses to list a tree's checks while a .json file in a check's validation/jin/ folder is not a receipt.
        (root / wrong_name).write_bytes(receipt.read_bytes())
    elif case == "bad-signature":
        data = json.loads(receipt.read_text())
        data["signature"] = "0" * 64
        receipt.write_text(json.dumps(data))
    elif case in ("removed-without-replacement", "removed-tests-list-without-receipt"):
        receipt.unlink()
    elif case in ("stale-receipt", "mixed-case-stale-receipt"):
        with (root / "src" / "x.txt").open("a") as source:
            source.write("changed\n")
    non_receipt = str(receipt_dir.relative_to(root) / "notes.json")
    unnamed_tests = str(receipt_dir.relative_to(root) / "tests-0123456789abcdef.txt")
    (root / unnamed_tests).write_text("hand-written\n")
    if case == "removed-tests-list":
        subprocess.run(["git", "-C", str(root), "add", receipt_path, tests_path], check=True)
        subprocess.run(["git", "-C", str(root), "commit", "-qm", "replacement receipt"], check=True)
    files, expected = {
        "hand-written": ([handwritten], [handwritten]),
        "wrong-name": ([wrong_name], [wrong_name]),
        "bad-signature": ([receipt_path], [receipt_path]),
        "receipt-and-tests": ([receipt_path, tests_path], []),
        "removed-receipt": ([removed, receipt_path], [removed]),
        "removed-without-replacement": ([receipt_path], [receipt_path]),
        "removed-tests-list": ([removed_tests, receipt_path], []),
        "removed-tests-list-without-receipt": ([removed_tests], [removed_tests]),
        "removed-non-receipt": ([non_receipt, receipt_path], [non_receipt]),
        "stale-receipt": ([receipt_path, tests_path], []),
        "mixed-case-receipt-and-tests": ([receipt_path, tests_path], []),
        "mixed-case-stale-receipt": ([receipt_path, tests_path], []),
        "unnamed-tests-list": ([unnamed_tests, receipt_path], [unnamed_tests]),
        "earlier-tests-list": ([receipt_path, tests_path], []),
    }[case]
    zone_docs(home, {})
    t = team(root, [{"name": "tooling", "path": "src", "owns": ["src"], "role": "zone"}],
             {"tooling": ["src"]})
    t.c = lambda key, default: ["jin.toml"] if key == "root_files" else default
    with patch.object(cl, "HERE", home / "bin"):
        if case == "earlier-tests-list":
            assert cl.g1_outside_walls(t, {"zone": "tooling", "tree": str(root)}, files) == []
            subprocess.run(["git", "-C", str(root), "add", "validation"], check=True)
            subprocess.run(["git", "-C", str(root), "commit", "-qm", "first receipt"], check=True)
            with (root / "src" / "test_x.py").open("a") as source:
                source.write("def test_two(): assert True\n")
            subprocess.run(["git", "-C", str(root), "add", "src/test_x.py"], check=True)
            subprocess.run(["git", "-C", str(root), "commit", "-qm", "second test"], check=True)
            subprocess.run(["ccjin", "run", check_id, "--json"], cwd=root, env=env, check=True, capture_output=True)
            receipt = next(receipt_dir.glob("*.json"))
            current_tests = next(p for p in receipt_dir.glob("tests-*.txt") if p != tests and p.name != Path(unnamed_tests).name)
            files = [str(receipt.relative_to(root)), tests_path, str(current_tests.relative_to(root))]
        assert cl.g1_outside_walls(t, {"zone": "tooling", "tree": str(root)}, files) == expected


@pytest.mark.parametrize(
    "merge_into,names,outside,refused_file",
    [
        pytest.param("A", ["wa", "wb"], False, None, id="partner-merged-in-set"),
        pytest.param("partner-ff", ["wa", "wb"], False, "B/b.txt", id="fast-forward-onto-partner-tip"),
        pytest.param("A", ["wa"], False, "B/b.txt", id="partner-merged-alone"),
        pytest.param("B", ["wa", "wb"], True, "B/x.txt", id="own-outside-merged-by-partner"),
        pytest.param("side", ["wa", "wb"], False, "B/x.txt", id="side-branch-own-edit-partner-merged"),
        pytest.param("C", ["wa", "wb"], False, "C/c.txt", id="outside-lane-via-partner"),
        pytest.param("evil", ["wa", "wb"], False, "B/x.txt", id="outside-edit-in-partner-merge"),
        pytest.param("evil-ff", ["wa", "wb"], False, "C/x.txt", id="fast-forward-onto-evil-merge"),
    ],
)
def test_checked_members_partner_merge_walls(tmp_path, merge_into, names, outside, refused_file):
    home = tmp_path / "home"
    home.mkdir()
    env = setup.environment(home, **setup.COMMITTER, CODETEAM_LAND_TOOL="1")
    cl = setup.load_entry("cl_set_partner_walls", run=None, env=env, clear=True, register=True)

    with patch.dict(os.environ, env, clear=True):
        team, trees, _ = setup.partner_repo(cl, tmp_path, merge_into, outside)
        for zone, name in (("A", "wa"), ("B", "wb")):
            if name in names:
                team.save_wo({"wo": name, "zone": zone, "tree": str(trees[zone]), "branch": f"wo/{zone}"})

        stderr = io.StringIO()
        members = None
        with contextlib.redirect_stderr(stderr):
            try:
                members = cl.checked_members(team, names)
            except SystemExit:
                pass
        assert (members is None) == (refused_file is not None), stderr.getvalue()
        if refused_file is not None:
            assert "walls" in stderr.getvalue()
            assert refused_file in stderr.getvalue()
        else:
            assert [rec["wo"] for rec, _ in members] == ["wa", "wb"]


@pytest.mark.parametrize(
    "merge_into,as_set,expected",
    [
        pytest.param("A", True, "clean", id="set-clean-partner-merge"),
        pytest.param("edit", True, "edit", id="set-partner-merge-with-own-edit"),
        pytest.param("A", False, "lone", id="lone-partner-merge"),
        pytest.param("ff", True, "ff", id="set-fast-forward-fails-closed"),
    ],
)
def test_stage3_record_partner_ranges(tmp_path, merge_into, as_set, expected):
    home = tmp_path / "home"
    home.mkdir()
    env = setup.environment(home, **setup.COMMITTER, CODETEAM_LAND_TOOL="1")
    cl = setup.load_entry("cl_stage3_partner_ranges", run=None, env=env, clear=True, register=True)
    with patch.dict(os.environ, env, clear=True):
        team, trees, commits = setup.partner_repo(cl, tmp_path, merge_into)
        records = [{"wo": f"w{zone.lower()}", "zone": zone, "tree": str(trees[zone]),
                    "tip": setup.git_out(trees[zone], "rev-parse", "HEAD")} for zone in ("A", "B")]
        row = cl.stage3_record(team, records[0], records if as_set else None)
        expected_commits = {
            "clean": {commits["A"]},
            "edit": {commits["A"], commits["merge"]},
            "lone": {commits["A"], commits["B"]},
            "ff": {commits["A"], commits["B"]},
        }
        assert set(row["commits"]["Kong"]) == expected_commits[expected]
        row["recipient"] = "Kong"
        if as_set:
            row["with"] = [{key: records[1][key] for key in ("wo", "zone", "tip")}]
        request = cl.stage3_request(team, [row])
        command = request.split(f"; codeteam-land {team.manifest} reviewed {row['wo']}", 1)[0].split(": ", 2)[-1]
        if as_set:
            args = shlex.split(command)
            assert args[:5] == ["git", "-C", str(team.repo), "show", "--cc"]
            assert set(args[5:]) == expected_commits[expected]
            assert len(args[5:]) == len(expected_commits[expected])
        else:
            assert f"log --no-merges -p {records[0]['tip']} --not" in command


if __name__ == "__main__":
    test_a_glob_zone_owns_the_docs_zone_docs_names_for_its_folder()
    test_a_named_lane_keeps_its_own_path()
    test_the_walls_landing_reads_allow_a_root_lock_unless_the_orchestrator_owns_it()
    print("all passed")
