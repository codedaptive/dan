#!/opt/homebrew/bin/python3 -u
"""Landing and revert messages omit commit IDs."""
import importlib.machinery
import importlib.util
import io
import json
import re
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
loader = importlib.machinery.SourceFileLoader("message_test_setup", str(ROOT / "tests/unit/land-v54.py"))
spec = importlib.util.spec_from_loader(loader.name, loader)
setup = importlib.util.module_from_spec(spec)
loader.exec_module(setup)
cl = setup.cl


def test_landing_merge_body_contains_subjects_only():
    with tempfile.TemporaryDirectory() as tmp:
        team = setup.team_at(Path(tmp))
        calls = []
        def git(repo, *args, **kwargs):
            calls.append(args)
            return SimpleNamespace(returncode=0, stdout="tree\n" if args[0] == "merge-tree" else "commit\n", stderr="")
        def out(repo, *args):
            if args[1] == "--format=%s":
                return "one\ntwo"
            if args[1] == "--format=%h %s":
                return "abc1234 one\ndef5678 two"
            raise AssertionError(args)
        with patch.object(cl, "git", side_effect=git), patch.object(cl, "out", side_effect=out):
            assert cl.merge_landing_member(team, "base", "old", {"wo": "wo-x", "zone": "a"}, "tip") == ("commit", [])
        commit = next(args for args in calls if args[0] == "commit-tree")
        message = commit[commit.index("-m") + 1]
        assert message == cl.landing_message("wo-x", "a", "one\ntwo")
        assert not re.search(r"[0-9a-f]{7,}", message)


def test_revert_message_names_work_order_not_commit_id():
    with tempfile.TemporaryDirectory() as tmp:
        team = setup.team_at(Path(tmp))
        h = "0123456789abcdef0123456789abcdef01234567"
        (team.dir / "landed.log").write_text(json.dumps({"wos": ["wo-x"], "hash": h, "zone": "a"}) + "\n")
        calls = []
        def git(repo, *args, **kwargs):
            calls.append(args)
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        def out(repo, *args):
            if args[0] == "rev-list":
                return h + " parent"
            if args == ("log", "-1", "--format=%B"):
                return 'Revert "wo-x (a)"\n\nThis reverts commit 0123456789abcdef0123456789abcdef01234567.\n'
            raise AssertionError(args)
        def cut(team, zone, wo):
            team.save_wo({"wo": wo, "tree": str(team.root / wo)})
        with patch.object(cl, "git", side_effect=git), patch.object(cl, "out", side_effect=out), \
                patch.object(cl, "wo_cut_git", side_effect=cut), patch.object(cl, "cmd_land"):
            cl.cmd_revert(team, SimpleNamespace(wo="wo-x"))
        amend = next(args for args in calls if args[:2] == ("commit", "--amend"))
        message = amend[amend.index("-m") + 1]
        assert message == 'Revert "wo-x (a)"\n\nThis reverts wo-x.\n\n' + cl.MADE_BY
        assert not re.search(r"[0-9a-f]{7,}", message)


GIT_REVERT_BODY = ('Revert "revert(a): take 1111111111 off exchange before the v5 move"\n\n'
                   'This reverts commit aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.\n')


def run_reverts(team, reverts):
    """Drive migrate's reverts step with git faked; returns the work orders it cut and every git call."""
    cut, calls = [], []
    def git(repo, *args, **kwargs):
        calls.append((args, kwargs))
        return SimpleNamespace(returncode=0, stdout="", stderr="")
    def out(repo, *args):
        if args == ("log", "-1", "--format=%B"):
            return GIT_REVERT_BODY
        return "/common" if "--git-common-dir" in args else "tip"
    def cut_tree(team, zone, wo, staff_as_orc=False):
        cut.append(wo)
        team.save_wo({"wo": wo, "tree": str(team.root / wo)})
    kinds = {"exchange": [], "integration": [], "lane": [], "request": [], "other": []}
    with patch.object(cl, "git", side_effect=git), patch.object(cl, "out", side_effect=out), \
            patch.object(cl, "v2_layout", return_value=("exchange", "lane/", kinds, [])), \
            patch.object(cl, "exchange_reverts", return_value=reverts), \
            patch.object(cl, "wo_cut_git", side_effect=cut_tree):
        try:
            cl.cmd_migrate(team, SimpleNamespace(step="reverts"))
        except SystemExit as exc:
            assert not exc.code, exc.code
    return cut, calls


ORIG1 = "1111111111111111111111111111111111111111"
ORIG2 = "2222222222222222222222222222222222222222"
SHA1 = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
SHA2 = "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"


def test_reland_revert_message_names_work_order_not_commit_id():
    subject = GIT_REVERT_BODY.splitlines()[0].removeprefix('Revert "').removesuffix('"')
    match = cl.REVERT_SUBJECT.match(subject)
    assert match and match.groupdict() == {"zone": "a", "sha": "1111111111"}
    with tempfile.TemporaryDirectory() as tmp:
        team = setup.team_at(Path(tmp))
        _, calls = run_reverts(team, [(SHA1, "a", ORIG1)])
        revert = next(c for c in calls if c[0][0] == "revert")
        amend = next(c for c in calls if c[0][:2] == ("commit", "--amend"))
        message = amend[0][amend[0].index("-m") + 1]
        assert message == "v2-reland-a-1: bring back the work taken off exchange before the v5 move\n", repr(message)
        assert not re.search(r"[0-9a-f]{7,}", message)
        assert amend[1].get("env") == revert[1].get("env")


def test_reland_amend_that_fails_is_reported():
    with tempfile.TemporaryDirectory() as tmp:
        team = setup.team_at(Path(tmp))
        team.zones["a"] = ["a"]
        tree = team.root / "v2-reland-a-1"
        merge_msg = Path(tmp) / "MERGE_MSG"
        calls = []
        def git(repo, *args, **kwargs):
            calls.append(args)
            if args[:2] == ("commit", "--amend"):
                if kwargs.get("check", True):
                    raise SystemExit(1)
                return SimpleNamespace(returncode=1, stdout="", stderr="signer failed")
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        def out(repo, *args):
            if args == ("rev-parse", "--git-path", "MERGE_MSG"):
                return str(merge_msg if repo == str(tree) else Path(tmp) / "other-git-dir" / "MERGE_MSG")
            if args == ("write-tree",):
                return "tree-before" if repo == str(tree) else "other-tree"
            return "/common" if "--git-common-dir" in args else "tip"
        def cut_tree(team, zone, wo, staff_as_orc=False):
            team.save_wo({"wo": wo, "tree": str(tree)})
        kinds = {"exchange": [], "integration": [], "lane": [], "request": [], "other": []}
        output = io.StringIO()
        with patch.object(cl, "git", side_effect=git), patch.object(cl, "out", side_effect=out), \
                patch.object(cl, "v2_layout", return_value=("exchange", "lane/", kinds, [])), \
                patch.object(cl, "exchange_reverts", return_value=[(SHA1, "a", ORIG1)]), \
                patch.object(cl, "wo_cut_git", side_effect=cut_tree), redirect_stdout(output):
            try:
                cl.cmd_migrate(team, SimpleNamespace(step="reverts"))
            except SystemExit as exc:
                assert exc.code == cl.REFUSED, f"exit {exc.code}, expected {cl.REFUSED}"
            else:
                raise AssertionError("failed amend did not exit REFUSED")
        assert any(args[:2] == ("commit", "--amend") for args in calls)
        assert "0 reverted item(s) back as work orders in progress" in output.getvalue().splitlines()
        assert ("v2-reland-a-1: re-applied 1111111111 but could not retitle its commit (exit 1); "
                "the commit still has git's title") in output.getvalue().splitlines()
        team.notify.assert_called_once_with(
            "Coord-a", "NOTE",
            "v2-reland-a-1: the work taken off exchange before the v5 move (1111111111) is back in its work "
            f"order tree, {tree}, but git could not retitle its commit (exit 1). Amend it there to the work order's "
            "message and land it (codeteam-land land v2-reland-a-1).")
        assert not merge_msg.exists()


def test_reland_conflict_leaves_work_order_message_not_git_title():
    with tempfile.TemporaryDirectory() as tmp:
        team = setup.team_at(Path(tmp))
        merge_msg = Path(tmp) / "MERGE_MSG"
        merge_msg.write_text(GIT_REVERT_BODY)
        revert_head = Path(tmp) / "REVERT_HEAD"
        revert_head.write_text(SHA1 + "\n")
        tree = str(team.root / "v2-reland-a-1")
        calls, events = [], []
        def git(repo, *args, **kwargs):
            calls.append(args)
            events.append(("git", repo, args))
            return SimpleNamespace(returncode=1 if args[0] == "revert" else 0, stdout="", stderr="")
        def out(repo, *args):
            if args == ("write-tree",):
                events.append(("out", repo, args))
                return "tree-before"
            # Only the reland tree's git dir holds the revert in progress; any other repo's has neither file.
            if args == ("diff", "--cached", "--name-only"):
                return "A/extra" if repo == tree else ""
            if args[:2] == ("rev-parse", "--git-path"):
                return str({"MERGE_MSG": merge_msg, "REVERT_HEAD": revert_head}[args[2]] if repo == tree
                           else Path(tmp) / "other-git-dir" / args[2])
            return "/common" if "--git-common-dir" in args else "tip"
        def cut_tree(team, zone, wo, staff_as_orc=False):
            team.save_wo({"wo": wo, "tree": str(team.root / wo)})
        kinds = {"exchange": [], "integration": [], "lane": [], "request": [], "other": []}
        output = io.StringIO()
        with patch.object(cl, "git", side_effect=git), patch.object(cl, "out", side_effect=out), \
                patch.object(cl, "v2_layout", return_value=("exchange", "lane/", kinds, [])), \
                patch.object(cl, "exchange_reverts", return_value=[(SHA1, "a", ORIG1)]), \
                patch.object(cl, "wo_cut_git", side_effect=cut_tree), redirect_stdout(output):
            try:
                cl.cmd_migrate(team, SimpleNamespace(step="reverts"))
            except SystemExit as exc:
                assert exc.code == cl.REFUSED
            else:
                raise AssertionError("conflicting revert did not exit REFUSED")
        assert ("v2-reland-a-1: re-applying 1111111111 stopped (exit 1) with its revert in progress; "
                "the tree is left mid-revert for its lead") in output.getvalue().splitlines()
        assert not any(args[:2] == ("commit", "--amend") for args in calls)
        message = merge_msg.read_text()
        assert message == "v2-reland-a-1: bring back the work taken off exchange before the v5 move\n", repr(message)
        assert not re.search(r"[0-9a-f]{7,}", message)
        assert [event for event in events if event[0] == "out"] == [("out", tree, ("write-tree",))]
        assert events.index(("out", tree, ("write-tree",))) < next(
            i for i, event in enumerate(events) if event[0] == "git" and event[2][0] == "revert")


def test_reland_revert_that_never_starts_applies_nothing():
    with tempfile.TemporaryDirectory() as tmp:
        team = setup.team_at(Path(tmp))
        team.zones["a"] = ["a"]
        tree = team.root / "v2-reland-a-1"
        merge_msg = Path(tmp) / "MERGE_MSG"
        revert_head = Path(tmp) / "REVERT_HEAD"
        calls = []
        def git(repo, *args, **kwargs):
            calls.append(args)
            return SimpleNamespace(returncode=128 if args[0] == "revert" else 0, stdout="", stderr="")
        def out(repo, *args):
            # The reland tree's git dir: no revert in progress there. Another repo's dir holds one, so a lookup in
            # the wrong repo would take the conflict branch.
            if args == ("write-tree",):
                return "tree-before" if repo == str(tree) else "other-tree"
            if args[:2] == ("rev-parse", "--git-path"):
                if repo == str(tree):
                    return str({"MERGE_MSG": merge_msg, "REVERT_HEAD": revert_head}[args[2]])
                other = Path(tmp) / "other-git-dir"
                other.mkdir(exist_ok=True)
                (other / "REVERT_HEAD").write_text(SHA1 + "\n")
                return str(other / args[2])
            return "/common" if "--git-common-dir" in args else ""
        def cut_tree(team, zone, wo, staff_as_orc=False):
            team.save_wo({"wo": wo, "tree": str(tree)})
        kinds = {"exchange": [], "integration": [], "lane": [], "request": [], "other": []}
        output = io.StringIO()
        with patch.object(cl, "git", side_effect=git), patch.object(cl, "out", side_effect=out), \
                patch.object(cl, "v2_layout", return_value=("exchange", "lane/", kinds, [])), \
                patch.object(cl, "exchange_reverts", return_value=[(SHA1, "a", ORIG1)]), \
                patch.object(cl, "wo_cut_git", side_effect=cut_tree), redirect_stdout(output):
            try:
                cl.cmd_migrate(team, SimpleNamespace(step="reverts"))
            except SystemExit as exc:
                assert exc.code == cl.REFUSED
            else:
                raise AssertionError("failed revert did not exit REFUSED")
        assert not any(args[:2] == ("commit", "--amend") for args in calls)
        assert not merge_msg.exists(), "failed revert must not create MERGE_MSG"
        assert ("v2-reland-a-1: git revert applied nothing of 1111111111 (exit 128); "
                "the tree's index is as it was before the revert") in output.getvalue().splitlines(), output.getvalue()
        assert "left mid-revert" not in output.getvalue()
        team.notify.assert_called_once_with(
            "Coord-a", "NOTE",
            "v2-reland-a-1: git revert applied nothing of the work taken off exchange before the v5 move "
            f"(1111111111) (exit 128); its work order tree, {tree}, is as it was before the revert.")


def test_reland_revert_whose_commit_fails_leaves_reland_title_in_merge_msg():
    with tempfile.TemporaryDirectory() as tmp:
        team = setup.team_at(Path(tmp))
        team.zones["a"] = ["a"]
        tree = team.root / "v2-reland-a-1"
        merge_msg = Path(tmp) / "MERGE_MSG"
        merge_msg.write_text(GIT_REVERT_BODY)
        revert_head = Path(tmp) / "REVERT_HEAD"
        calls = []
        trees = iter(["tree-before", "tree-after"])
        def git(repo, *args, **kwargs):
            calls.append(args)
            return SimpleNamespace(returncode=1 if args[0] == "revert" else 0, stdout="", stderr="")
        def out(repo, *args):
            if args == ("write-tree",):
                return next(trees) if repo == str(tree) else "other-tree"
            if args == ("diff", "--cached", "--name-only"):
                return "A/extra" if repo == str(tree) else ""
            if args[:2] == ("rev-parse", "--git-path"):
                return str({"MERGE_MSG": merge_msg, "REVERT_HEAD": revert_head}[args[2]] if repo == str(tree)
                           else Path(tmp) / "other-git-dir" / args[2])
            return "/common" if "--git-common-dir" in args else "tip"
        def cut_tree(team, zone, wo, staff_as_orc=False):
            team.save_wo({"wo": wo, "tree": str(tree)})
        kinds = {"exchange": [], "integration": [], "lane": [], "request": [], "other": []}
        output = io.StringIO()
        with patch.object(cl, "git", side_effect=git), patch.object(cl, "out", side_effect=out), \
                patch.object(cl, "v2_layout", return_value=("exchange", "lane/", kinds, [])), \
                patch.object(cl, "exchange_reverts", return_value=[(SHA1, "a", ORIG1)]), \
                patch.object(cl, "wo_cut_git", side_effect=cut_tree), redirect_stdout(output):
            try:
                cl.cmd_migrate(team, SimpleNamespace(step="reverts"))
            except SystemExit as exc:
                assert exc.code == cl.REFUSED
            else:
                raise AssertionError("failed revert did not exit REFUSED")
        assert not any(args[:2] == ("commit", "--amend") for args in calls)
        message = merge_msg.read_text()
        assert message == "v2-reland-a-1: bring back the work taken off exchange before the v5 move\n", repr(message)
        assert not re.search(r"[0-9a-f]{7,}", message)
        assert ("v2-reland-a-1: re-applying 1111111111 is applied and staged but not committed (exit 1); "
                "its lead commits it from the work order's message") in output.getvalue().splitlines()
        assert "holds none of it" not in output.getvalue()
        team.notify.assert_called_once_with(
            "Coord-a", "NOTE",
            "v2-reland-a-1: the work taken off exchange before the v5 move (1111111111) is applied and staged "
            f"in its work order tree, {tree}, but git could not commit it (exit 1). Commit it there with the work "
            "order's message (in MERGE_MSG) and land it (codeteam-land land v2-reland-a-1).")


def test_reland_revert_with_only_unstaged_changes_applies_nothing():
    with tempfile.TemporaryDirectory() as tmp:
        team = setup.team_at(Path(tmp))
        team.zones["a"] = ["a"]
        tree = team.root / "v2-reland-a-1"
        merge_msg = Path(tmp) / "MERGE_MSG"
        revert_head = Path(tmp) / "REVERT_HEAD"
        calls = []
        def git(repo, *args, **kwargs):
            calls.append(args)
            return SimpleNamespace(returncode=1 if args[0] == "revert" else 0, stdout="", stderr="")
        def out(repo, *args):
            if args == ("status", "--porcelain", "--untracked-files=no"):
                return " M A/extra" if repo == str(tree) else ""
            if args == ("write-tree",):
                return "tree-before" if repo == str(tree) else "other-tree"
            if args[:2] == ("rev-parse", "--git-path"):
                return str({"MERGE_MSG": merge_msg, "REVERT_HEAD": revert_head}[args[2]] if repo == str(tree)
                           else Path(tmp) / "other-git-dir" / args[2])
            return "/common" if "--git-common-dir" in args else ""
        def cut_tree(team, zone, wo, staff_as_orc=False):
            team.save_wo({"wo": wo, "tree": str(tree)})
        kinds = {"exchange": [], "integration": [], "lane": [], "request": [], "other": []}
        output = io.StringIO()
        with patch.object(cl, "git", side_effect=git), patch.object(cl, "out", side_effect=out), \
                patch.object(cl, "v2_layout", return_value=("exchange", "lane/", kinds, [])), \
                patch.object(cl, "exchange_reverts", return_value=[(SHA1, "a", ORIG1)]), \
                patch.object(cl, "wo_cut_git", side_effect=cut_tree), redirect_stdout(output):
            try:
                cl.cmd_migrate(team, SimpleNamespace(step="reverts"))
            except SystemExit as exc:
                assert exc.code == cl.REFUSED
            else:
                raise AssertionError("failed revert did not exit REFUSED")
        assert not any(args[:2] == ("commit", "--amend") for args in calls)
        assert not merge_msg.exists(), "unstaged-only tree must not get a MERGE_MSG"
        assert ("v2-reland-a-1: git revert applied nothing of 1111111111 (exit 1); "
                "the tree's index is as it was before the revert") in output.getvalue().splitlines(), output.getvalue()
        assert "staged" not in output.getvalue()
        team.notify.assert_called_once_with(
            "Coord-a", "NOTE",
            "v2-reland-a-1: git revert applied nothing of the work taken off exchange before the v5 move "
            f"(1111111111) (exit 1); its work order tree, {tree}, is as it was before the revert.")


def run_revert_with_unchanged_index(tmp, code, staged, existing_message=None, revert_message=None):
    team = setup.team_at(Path(tmp))
    team.zones["a"] = ["a"]
    tree = team.root / "v2-reland-a-1"
    merge_msg = Path(tmp) / "MERGE_MSG"
    if existing_message is not None:
        merge_msg.write_text(existing_message)
    revert_head = Path(tmp) / "REVERT_HEAD"
    calls = []
    def git(repo, *args, **kwargs):
        calls.append(args)
        if args[0] == "revert" and revert_message is not None:
            assert repo == str(tree)
            assert not merge_msg.exists()
            merge_msg.write_text(revert_message)
        return SimpleNamespace(returncode=code if args[0] == "revert" else 0, stdout="", stderr="")
    def out(repo, *args):
        if args == ("write-tree",):
            return "tree-with-staged-work" if repo == str(tree) else "other-tree"
        if args == ("diff", "--cached", "--name-only"):
            return "B/staged" if repo == str(tree) and staged else ""
        if args == ("status", "--porcelain", "--untracked-files=no"):
            return "M  B/staged" if repo == str(tree) and staged else ""
        if args[:2] == ("rev-parse", "--git-path"):
            return str({"MERGE_MSG": merge_msg, "REVERT_HEAD": revert_head}[args[2]] if repo == str(tree)
                       else Path(tmp) / "other-git-dir" / args[2])
        return "/common" if "--git-common-dir" in args else "tip"
    def cut_tree(team, zone, wo, staff_as_orc=False):
        team.save_wo({"wo": wo, "tree": str(tree)})
    kinds = {"exchange": [], "integration": [], "lane": [], "request": [], "other": []}
    output = io.StringIO()
    with patch.object(cl, "git", side_effect=git), patch.object(cl, "out", side_effect=out), \
            patch.object(cl, "v2_layout", return_value=("exchange", "lane/", kinds, [])), \
            patch.object(cl, "exchange_reverts", return_value=[(SHA1, "a", ORIG1)]), \
            patch.object(cl, "wo_cut_git", side_effect=cut_tree), redirect_stdout(output):
        try:
            cl.cmd_migrate(team, SimpleNamespace(step="reverts"))
        except SystemExit as exc:
            assert exc.code == cl.REFUSED
        else:
            raise AssertionError("failed revert did not exit REFUSED")
    return team, tree, merge_msg, output.getvalue(), calls


def test_reland_revert_refused_over_staged_work_applies_nothing():
    with tempfile.TemporaryDirectory() as tmp:
        team, tree, merge_msg, output, calls = run_revert_with_unchanged_index(tmp, 128, True)
        assert not any(args[:2] == ("commit", "--amend") for args in calls)
        assert not merge_msg.exists(), "pre-existing staged work must not get a MERGE_MSG"
        line = ("v2-reland-a-1: git revert applied nothing of 1111111111 (exit 128); "
                "the tree's index is as it was before the revert")
        assert line in output.splitlines(), output
        assert "staged" not in output
        team.notify.assert_called_once_with(
            "Coord-a", "NOTE",
            "v2-reland-a-1: git revert applied nothing of the work taken off exchange before the v5 move "
            f"(1111111111) (exit 128); its work order tree, {tree}, is as it was before the revert.")


def test_reland_empty_revert_applies_nothing():
    with tempfile.TemporaryDirectory() as tmp:
        _, _, merge_msg, output, calls = run_revert_with_unchanged_index(tmp, 1, False, revert_message=GIT_REVERT_BODY)
        assert not any(args[:2] == ("commit", "--amend") for args in calls)
        message = merge_msg.read_text()
        assert message == "v2-reland-a-1: bring back the work taken off exchange before the v5 move\n", repr(message)
        assert not re.search(r"[0-9a-f]{7,}", message)
        assert ("v2-reland-a-1: git revert applied nothing of 1111111111 (exit 1); "
                "the tree's index is as it was before the revert") in output.splitlines(), output


def test_reland_revert_keeps_merge_msg_from_before():
    with tempfile.TemporaryDirectory() as tmp:
        _, _, merge_msg, output, calls = run_revert_with_unchanged_index(
            tmp, 128, False, existing_message="unrelated message\n")
        assert not any(args[:2] == ("commit", "--amend") for args in calls)
        assert merge_msg.read_text() == "unrelated message\n"
        assert ("v2-reland-a-1: git revert applied nothing of 1111111111 (exit 128); "
                "the tree's index is as it was before the revert") in output.splitlines(), output


def test_reland_names_count_up_and_rerun_cuts_nothing():
    with tempfile.TemporaryDirectory() as tmp:
        team = setup.team_at(Path(tmp))
        assert run_reverts(team, [(SHA1, "a", ORIG1)])[0] == ["v2-reland-a-1"]
        assert team.wo("v2-reland-a-1")["reland_of"] == ORIG1
        assert run_reverts(team, [(SHA1, "a", ORIG1), (SHA2, "a", ORIG2)])[0] == ["v2-reland-a-2"]
        assert run_reverts(team, [(SHA1, "a", ORIG1), (SHA2, "a", ORIG2)])[0] == []


def test_reland_landed_record_still_holds_its_orig():
    with tempfile.TemporaryDirectory() as tmp:
        team = setup.team_at(Path(tmp))
        run_reverts(team, [(SHA1, "a", ORIG1)])
        team.wo_file("v2-reland-a-1").rename(team.wo_file("v2-reland-a-1").with_suffix(".landed.json"))
        assert run_reverts(team, [(SHA1, "a", ORIG1), (SHA2, "a", ORIG2)])[0] == ["v2-reland-a-2"]


def test_reland_skips_orig_with_old_format_record():
    with tempfile.TemporaryDirectory() as tmp:
        team = setup.team_at(Path(tmp))
        old = team.dir / "wo" / f"v2-reland-a-{ORIG1[:8]}.landed.json"
        old.parent.mkdir(parents=True, exist_ok=True)
        old.write_text(json.dumps({"wo": old.name[:-len(".landed.json")], "migrated": "v2 reland"}))
        assert run_reverts(team, [(SHA1, "a", ORIG1)])[0] == []


if __name__ == "__main__":
    failed = 0
    for name, test in list(globals().items()):
        if name.startswith("test_") and callable(test):
            try:
                test()
                print(f"PASS {name}")
            except Exception as exc:
                failed += 1
                print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"{failed} failed" if failed else "all passed")
    sys.exit(bool(failed))
