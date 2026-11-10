#!/opt/homebrew/bin/python3 -u
"""Isolated Stage 5 review and promotion contracts."""
import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_review", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def make_team(root):
    repo = root / "repo"
    repo.mkdir()
    manifest = root / "sample.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{root / "team"}"\n'
                        '[[lanes]]\nname = "A"\npath = "A"\n'
                        '[[assistants]]\nname = "Perkins"\n'
                        '[[assistants]]\nname = "Nagatha"\n'
                        '[land]\norchestrator = "Skippy"\n')
    team = cl.Team(str(manifest))
    team.notify = Mock()
    return team


def rec(wo, landed_at, zone="A"):
    return {"wo": wo, "zone": zone, "landed_commit": wo + "-hash", "landed_base": "base-" + wo,
            "landed_at": landed_at}


def review(team, wo):
    return json.loads((team.dir / "reviews" / f"{wo}.json").read_text())


def save_review(team, wo, state="pending"):
    row = {"wo": wo, "zone": "A", "feature": wo, "landed_commit": wo + "-hash", "base": "base",
           "landed_at": "2026-01-02", "handed": "2026-01-02", "seq": 1, "state": state,
           "by": None, "time": None, "findings": []}
    (team.dir / "reviews" / f"{wo}.json").write_text(json.dumps(row))


def cutover(team):
    (team.dir / "reviews" / "cutover.json").write_text(json.dumps({"commit": "cut", "time": "now"}))


def fake_git(*args, **kwargs):
    return SimpleNamespace(returncode=0 if args[-2:] == ("cut", "cut") else 1, stdout="", stderr="")


def call_reviewed(team, wo):
    with patch.object(cl, "Team", return_value=team), patch.dict(os.environ, {"CODETEAM_SESSION": "Kong"}), \
            patch.object(cl, "kong_changelog") as changelog:
        try:
            cl.main([str(team.manifest), "reviewed", wo])
        except SystemExit as exc:
            raise AssertionError(f"Kong's review of {wo} was refused: {exc}") from exc
    changelog.assert_not_called()


def test_review_order_and_outstanding():
    rows = [{"wo": "later", "state": "pending", "landed_at": "2026-02", "seq": 1},
            {"wo": "early2", "state": "pending", "landed_at": "2026-01", "seq": 2},
            {"wo": "early1", "state": "pending", "landed_at": "2026-01", "seq": 1},
            {"wo": "done", "state": "reviewed", "landed_at": "2025", "seq": 0}]
    assert [r["wo"] for r in cl.review_order(rows)] == ["early1", "early2", "later"]
    assert cl.request_outstanding({"wos": ["missing", "early1"]}, {r["wo"]: r for r in rows}) is True
    assert cl.request_outstanding({"wos": ["missing", "done"]}, {r["wo"]: r for r in rows}) is False
    assert cl.request_outstanding(None, {}) is False


def test_own_changes_and_request_text():
    assert cl.own_changes_command("/repo", "w1", "base", "hash") == "git -C /repo log --no-merges -p base..refs/landed/w1"
    assert cl.own_changes_command("/repo", "w1", "", "hash") == "git -C /repo log --no-merges -p hash^1..refs/landed/w1"
    items = [{"wo": "w1", "zone": "A", "feature": "feat", "landed_commit": "0123456789abcdef", "base": "base"}]
    text = cl.review_request_text("manifest", "/repo", items)
    for part in ("Stage 5 review, in landing order (1 work order)", "1. w1 (zone A, feature feat, landed 0123456789)",
                 "log --no-merges -p base..refs/landed/w1",
                 "codeteam-land manifest finding <feature> --wo <wo> --zone <zone> --where <file:line> "
                 "--severity 1|2|3 --kind <kind> --what <text> [--belongs <where it belongs>]",
                 "changelog/<wo>.md", "codeteam-land manifest reviewed <wo>"):
        assert part in text, part
    assert " show " not in text


def test_first_handoff_records_cutover_before_its_landing():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        ancestry = {("parent-hash", "parent-hash")}

        def git(repo, command, flag, ancestor, descendant, check):
            assert repo == team.repo and command == "merge-base" and flag == "--is-ancestor" and check is False
            return SimpleNamespace(returncode=0 if (ancestor, descendant) in ancestry else 1)

        def out(repo, command, revision):
            assert repo == team.repo and command == "rev-parse" and revision == "w1-hash^1"
            return "parent-hash"

        with patch.object(cl, "git", side_effect=git), patch.object(cl, "out", side_effect=out):
            cl.hand_to_review(team, [rec("w1", "2026-01-01")])
        assert json.loads((team.dir / "reviews" / "cutover.json").read_text())["commit"] == "parent-hash"
        assert (review(team, "w1")["state"], review(team, "w1")["by"]) == ("pending", None)


def test_handoff_set_outstanding_and_next_request():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        cutover(team)
        with patch.object(cl, "git", side_effect=fake_git), patch.object(cl, "out", return_value="cut"):
            cl.hand_to_review(team, [rec("w1", "2026-01-01"), rec("w2", "2026-01-02")])
            assert [review(team, w)["state"] for w in ("w1", "w2")] == ["pending", "pending"]
            assert team.notify.call_count == 1
            to, kind, text = team.notify.call_args.args
            assert (to, kind) == ("Kong", "REQUEST")
            assert text.index("1. w1") < text.index("2. w2")
            assert "log --no-merges -p base-w1..refs/landed/w1" in text
            assert "log --no-merges -p base-w2..refs/landed/w2" in text
            assert " show " not in text
            cl.hand_to_review(team, [rec("w3", "2026-01-03")])
            assert team.notify.call_count == 1
            call_reviewed(team, "w1")
            assert team.notify.call_count == 1
            call_reviewed(team, "w2")
            assert team.notify.call_count == 2
            assert "w3" in team.notify.call_args.args[2]
            assert json.loads((team.dir / "reviews" / "request.json").read_text())["wos"] == ["w3"]
            cl.hand_to_review(team, [rec("w1", "2026-01-01")])
            assert review(team, "w1")["state"] == "reviewed"


def test_stage5_error_does_not_skip_feature_rounds():
    team = SimpleNamespace(cfg={"review_after": {"enabled": True}}, log=Mock(), manifest=Path("team.toml"))
    record = {"wo": "api", "zone": "A", "landed_commit": "landed-hash"}
    with patch.object(cl, "hand_to_review", side_effect=ValueError("handoff failed")), \
            patch.object(cl, "load_feature", return_value={"feature": "api", "landed": []}), \
            patch.object(cl, "save_feature") as save, patch.object(cl, "features_due") as due, \
            patch.object(cl, "now", return_value="landed-time"):
        cl.after_landing(team, [record])
    assert save.call_args.args[1]["landed"] == [{"wo": "api", "zone": "A", "hash": "landed-hash",
                                                 "time": "landed-time", "review": "after"}]
    due.assert_called_once_with(team)
    assert "review_handoff_error" in team.log.call_args.args[0]


def test_after_landing_hands_off_when_feature_reviews_disabled():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        team.cfg["review_after"] = {"enabled": False}
        cutover(team)
        with patch.object(cl, "git", side_effect=fake_git), patch.object(cl, "out", return_value="cut"):
            cl.after_landing(team, [rec("w1", "2026-01-01")])
        assert (team.dir / "reviews" / "w1.json").exists(), "disabled feature reviews suppressed Stage 5 hand-off"
        assert review(team, "w1")["state"] == "pending"
        assert team.notify.call_count == 1


def test_delayed_handoff_order_uses_landed_at():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        cutover(team)
        with patch.object(cl, "git", side_effect=fake_git), patch.object(cl, "out", return_value="cut"), \
                patch.object(cl, "reviews_due"):
            cl.hand_to_review(team, [rec("later", "2026-02-01")])
            cl.hand_to_review(team, [rec("delayed", "2026-01-01")])
        with patch.object(cl, "out", return_value="cut"):
            assert cl.reviews_due(team) == ["delayed", "later"]


def test_kong_review_records_clean_and_changelog():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        cutover(team)
        save_review(team, "w1")
        with patch.object(cl, "now", return_value="review-time"), patch.object(cl, "out", return_value="cut"):
            call_reviewed(team, "w1")
        row = review(team, "w1")
        assert (row["state"], row["by"], row["time"], row["findings"]) == ("reviewed", "Kong", "review-time", [])


def test_kong_review_counts_guard_findings_but_not_dropped():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        cutover(team)
        save_review(team, "w1")
        (team.dir / "findings").mkdir()
        (team.dir / "findings" / "feat.json").write_text(json.dumps([
            {"id": "feat#1", "wos": ["w1"], "by": "Kong", "also": [], "state": "open"},
            {"id": "feat#2", "wos": ["w1"], "by": "Perkins", "also": ["Kong"], "state": "closed"},
            {"id": "feat#3", "wos": ["w1"], "by": "Kong", "also": [], "state": "dropped"},
            {"id": "feat#4", "wos": ["w1"], "by": "Perkins", "also": [], "state": "open"}]))
        with patch.object(cl, "out", return_value="cut"):
            call_reviewed(team, "w1")
        row = review(team, "w1")
        assert row["state"] == "reviewed, fixes open"
        assert row["findings"] == ["feat#1", "feat#2"]


def test_kong_review_without_record_is_refused():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        cutover(team)
        with patch.object(cl, "Team", return_value=team), patch.dict(os.environ, {"CODETEAM_SESSION": "Kong"}), \
                patch.object(cl, "out", return_value="cut"), contextlib.redirect_stderr(io.StringIO()) as err:
            try:
                cl.main([str(team.manifest), "reviewed", "missing"])
            except SystemExit as exc:
                assert exc.code != 0
            else:
                assert False, "missing review accepted"
        assert "missing" in err.getvalue() and "Stage 5" in err.getvalue()


def finding_args(zone="A"):
    return SimpleNamespace(feature="feat", same_as=None, wo=["w1"], zone=zone, where="A/a.py:1", severity=2,
                           kind="spec", what="wrong", belongs="")


def test_kong_finding_routes_to_coordinator_and_closes_on_landing():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        cl.save_feature(team, {"feature": "feat", "landed": [{"wo": "w1"}], "rounds": []})
        with patch.dict(os.environ, {"CODETEAM_SESSION": "Kong"}):
            cl.cmd_finding(team, finding_args())
        to, kind, text = team.notify.call_args.args
        assert (to, kind) == ("Coord-A", "REQUEST")
        assert text.startswith("FIX-FORWARD feat#1 | zone A | work orders w1 | sev 2 spec | A/a.py:1: wrong")
        assert cl.find_finding(team, "feat#1")["state"] == "open"
        team.cfg["review_after"] = {"enabled": False}
        with patch.object(cl, "hand_to_review", create=True):
            cl.after_landing(team, [{"wo": "fix1", "fixes": ["feat#1"]}])
        assert cl.find_finding(team, "feat#1")["state"] == "closed"
        assert cl.find_finding(team, "feat#1")["fixed_by"] == "fix1"


def test_kong_orc_finding_routes_to_orchestrator():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        cl.save_feature(team, {"feature": "feat", "landed": [{"wo": "w1"}], "rounds": []})
        with patch.dict(os.environ, {"CODETEAM_SESSION": "Kong"}):
            cl.cmd_finding(team, finding_args("orc"))
        assert team.notify.call_args.args[:2] == ("Skippy", "REQUEST")
        assert "FIX-FORWARD feat#1" in team.notify.call_args.args[2]


def test_perkins_finding_still_routes_to_orchestrator():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        cl.save_feature(team, {"feature": "feat", "landed": [{"wo": "w1"}], "rounds": []})
        with patch.dict(os.environ, {"CODETEAM_SESSION": "Perkins"}):
            cl.cmd_finding(team, finding_args())
        assert team.notify.call_args.args[:2] == ("Skippy", "REQUEST")
        assert "Route to Coord-A" in team.notify.call_args.args[2]


def test_finding_accepts_landed_record_without_feature_review():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        (team.dir / "wo" / "w1.landed.json").write_text(json.dumps({"wo": "w1", "zone": "A", "feature": "feat"}))
        with patch.dict(os.environ, {"CODETEAM_SESSION": "Kong"}):
            try:
                cl.cmd_finding(team, finding_args())
            except SystemExit as exc:
                raise AssertionError(f"landed work order was refused: {exc}") from exc
        assert cl.find_finding(team, "feat#1")["state"] == "open"


def test_docs_and_reverts_are_reviewed_but_orc_is_pending():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        cutover(team)
        with patch.object(cl, "git", side_effect=fake_git), patch.object(cl, "out", return_value="cut"):
            cl.hand_to_review(team, [rec("docs-x", "2026-01-01"), rec("revert-y", "2026-01-02"),
                                     rec("own", "2026-01-03", "orc")])
        for wo in ("docs-x", "revert-y"):
            row = review(team, wo)
            assert (row["state"], row["by"]) == ("reviewed", "codeteam-land")
            assert row["reason"] == "made by codeteam-land: a docs pass, Kong's changelog line or a revert; nothing to review"
        assert review(team, "own")["state"] == "pending"
        assert json.loads((team.dir / "reviews" / "request.json").read_text())["wos"] == ["own"]


def test_ensure_cutover_is_written_once():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        with patch.object(cl, "out", return_value="cut-hash") as out, patch.object(cl, "now", return_value="time"):
            assert cl.ensure_cutover(team) == "cut-hash"
            assert cl.ensure_cutover(team) == "cut-hash"
        assert out.call_count == 1
        assert json.loads((team.dir / "reviews" / "cutover.json").read_text()) == {"commit": "cut-hash", "time": "time"}


def test_precutover_landing_is_recorded_reviewed():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        cutover(team)
        before = rec("old", "2026-01-01")
        before["landed_commit"] = "cut"
        with patch.object(cl, "git", side_effect=fake_git), patch.object(cl, "out", return_value="cut"):
            cl.hand_to_review(team, [before])
        row = review(team, "old")
        assert (row["state"], row["by"], row["reason"]) == ("reviewed", "codeteam-land", "landed before the Stage 5 cut-over cut")
        team.notify.assert_not_called()


def test_unreviewed_landed_filters_ancestry_and_review_states():
    rows = [{"hash": "old", "wos": ["old"]}, {"hash": "new", "wos": ["pending", "done", "fixed", "missing"]},
            {"hash": "new", "wos": ["pending"]}, {"hash": "future", "wos": ["future"]}, {"promote": "new"}]
    reviews = {"pending": {"state": "pending"}, "done": {"state": "reviewed"},
               "fixed": {"state": "reviewed, fixes open"}}
    ancestor = lambda a, b: (a, b) in {("old", "cut"), ("old", "target"), ("new", "target")}
    assert cl.unreviewed_landed(rows, reviews, "cut", "target", ancestor) == ["pending", "missing"]


def test_owners_excludes_guard_from_default_and_configuration():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        assert cl.owners(team) == ["Perkins", "Nagatha"]
        team.cfg["review_after"] = {"owners": ["Kong", "Nagatha", "unknown", "Perkins"]}
        assert cl.owners(team) == ["Nagatha", "Perkins"]


def test_feature_round_notifies_other_reviewers_and_perkins_can_finish():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        cl.save_feature(team, {"feature": "w1", "tagged": False, "landed": [
            {"wo": "w1", "zone": "A", "hash": "hash", "time": "2026-01-01T00:00:00"}], "rounds": []})
        cl.features_due(team)
        assert [c.args[0] for c in team.notify.call_args_list] == ["Perkins", "Nagatha"]
        with patch.dict(os.environ, {"CODETEAM_SESSION": "Perkins"}), patch.object(cl, "now", return_value="review-time"):
            cl.cmd_reviewed(team, SimpleNamespace(feature="w1"))
        assert cl.load_feature(team, "w1")["rounds"][0]["reviewed"] == {"Perkins": "review-time"}


def test_open_fix_ids_all_severities_and_states():
    rows = [{"id": "f#1", "severity": 1, "state": "open"}, {"id": "f#2", "severity": 2, "state": "open"},
            {"id": "f#3", "severity": 3, "state": "open"}, {"id": "f#4", "severity": 1, "state": "closed"},
            {"id": "f#5", "severity": 3, "state": "dropped"}]
    assert cl.open_fix_ids(rows) == ["f#1", "f#2", "f#3"]


def test_promote_refuses_open_findings_before_git_or_validation():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        (team.dir / "findings").mkdir()
        (team.dir / "findings" / "feat.json").write_text(json.dumps([
            {"id": "feat#1", "state": "open", "severity": 1}, {"id": "feat#2", "state": "open", "severity": 3}]))
        (team.dir / "validation-results.jsonl").write_text(json.dumps(
            {"time": "now", "commit": "abc123", "result": "pass", "seconds": 1,
             "tests": [{"name": "suite", "result": "pass", "seconds": 1}]}) + "\n")
        with patch.object(cl, "Team", return_value=team), patch.object(cl, "git", return_value=SimpleNamespace(returncode=0)) as git, \
                patch.object(cl, "out", return_value="main"), patch.object(cl, "validation_rows", wraps=cl.validation_rows) as rows, \
                patch.object(cl, "stamp_docs", return_value=None), contextlib.redirect_stderr(io.StringIO()) as err, \
                contextlib.redirect_stdout(io.StringIO()):
            try:
                cl.main([str(team.manifest), "promote", "abc123"])
            except SystemExit as exc:
                assert exc.code != 0
            else:
                assert False, "promotion accepted open fixes"
        assert "feat#1" in err.getvalue() and "feat#2" in err.getvalue()
        assert "R-22" in err.getvalue() and "--fixes" in err.getvalue() and "finding-drop" in err.getvalue()
        git.assert_not_called()
        rows.assert_not_called()


def test_promote_proceeds_after_fix_closed_or_dropped():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        (team.dir / "findings").mkdir()
        path = team.dir / "findings" / "feat.json"
        (team.dir / "validation-results.jsonl").write_text(json.dumps(
            {"time": "now", "commit": "abc123", "result": "pass", "seconds": 1,
             "tests": [{"name": "suite", "result": "pass", "seconds": 1}]}) + "\n")
        for state in ("closed", "dropped"):
            path.write_text(json.dumps([{"id": "feat#1", "state": state, "severity": 2}]))
            def git(repo, *args, **kwargs):
                return SimpleNamespace(returncode=1 if args[:2] == ("merge-base", "--is-ancestor")
                                       and args[-1] == "main" else 0, stdout="", stderr="")
            with patch.object(cl, "Team", return_value=team), patch.object(cl, "git", side_effect=git), \
                    patch.object(cl, "out", return_value="main"), \
                    patch.object(cl, "stamp_docs", return_value=None), contextlib.redirect_stdout(io.StringIO()) as output, \
                    contextlib.redirect_stderr(io.StringIO()):
                try:
                    cl.main([str(team.manifest), "promote", "abc123"])
                except SystemExit as exc:
                    raise AssertionError(f"passing validation refused with finding {state}") from exc
            assert "promoted abc123 to main" in output.getvalue()


def test_pure_no_review_and_review_state():
    reason = "made by codeteam-land: a docs pass, Kong's changelog line or a revert; nothing to review"
    assert cl.no_review_reason("docs-x") == reason
    assert cl.no_review_reason("revert-y") == reason
    assert cl.no_review_reason("orc-work") is None
    assert cl.review_state([]) == "reviewed"
    assert cl.review_state(["feat#1"]) == "reviewed, fixes open"


def test_landing_record_carries_base_and_landed_at():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        entry = {"wo": "w1", "tip": "tip", "base": "base", "zones": ["A"]}
        records = {"w1": {"wo": "w1", "zone": "A"}}
        team.save_wo(records["w1"])
        with patch.object(cl, "git"), patch.object(cl, "cleanup_landing"), patch.object(cl, "now", return_value="landed-time"):
            cl.record_landing_members(team, entry, "old", records, [("w1", "merge")], False)
        landed = json.loads((team.dir / "wo" / "w1.landed.json").read_text())
        assert landed["landed_base"] == "base"
        assert landed["landed_at"] == "landed-time"


def test_unreviewed_up_to_reads_landed_log_and_records():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        cutover(team)
        rows = [{"hash": "old", "wos": ["old-wo"]},
                {"hash": "reviewed", "wos": ["reviewed-wo"]},
                {"hash": "pending", "wos": ["pending-wo"]}]
        (team.dir / "landed.log").write_text("".join(json.dumps(row) + "\n" for row in rows))
        save_review(team, "old-wo")
        save_review(team, "reviewed-wo", "reviewed")
        save_review(team, "pending-wo")
        ancestry = {("old", "cut"), ("old", "C"), ("reviewed", "C"), ("pending", "C")}

        def git(repo, command, flag, ancestor, descendant, check):
            assert repo == team.repo and command == "merge-base" and flag == "--is-ancestor" and check is False
            return SimpleNamespace(returncode=0 if (ancestor, descendant) in ancestry else 1)

        with patch.object(cl, "git", side_effect=git):
            assert cl.unreviewed_up_to(team, "C") == ["pending-wo"]
            save_review(team, "pending-wo", "reviewed")
            assert cl.unreviewed_up_to(team, "C") == []


def test_open_fixes_reads_all_finding_files():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        (team.dir / "findings").mkdir()
        (team.dir / "findings" / "a.json").write_text(json.dumps([{"id": "a#1", "state": "open", "severity": 1}]))
        (team.dir / "findings" / "b.json").write_text(json.dumps([{"id": "b#1", "state": "closed", "severity": 2},
                                                                  {"id": "b#2", "state": "open", "severity": 3}]))
        assert cl.open_fixes(team) == ["a#1", "b#2"]


failed = 0
for test in [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]:
    try:
        test()
        print(f"  PASS {test.__name__}")
    except (Exception, SystemExit) as exc:
        failed += 1
        print(f"  FAIL {test.__name__}: {type(exc).__name__}: {exc}")
print(f"{failed} failed" if failed else "all passed")
sys.exit(1 if failed else 0)
