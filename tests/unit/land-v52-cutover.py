#!/opt/homebrew/bin/python3 -u
"""Isolated Stage 5 cut-over contracts."""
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
loader = importlib.machinery.SourceFileLoader("cl_cutover", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)

CUT_TIME = "2026-11-10T12:00:00-06:00"
VERDICT = {"verdict": "land", "reason": "old reason", "time": "old time", "base": "b", "tip": "t"}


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


def cutover(team):
    (team.dir / "reviews" / "cutover.json").write_text(json.dumps({"commit": "cut", "time": CUT_TIME}))


def save_review(team, wo, state="pending"):
    row = {"wo": wo, "zone": "A", "feature": wo, "landed_commit": "cut", "base": "base",
           "landed_at": "2026-01-02", "handed": "2026-01-02", "seq": 1, "state": state,
           "by": None, "time": None, "findings": []}
    (team.dir / "reviews" / f"{wo}.json").write_text(json.dumps(row))
    return row


def review(team, wo):
    return json.loads((team.dir / "reviews" / f"{wo}.json").read_text())


def rec(wo):
    return {"wo": wo, "zone": "A", "landed_commit": "cut", "landed_base": "base", "landed_at": "2026-01-01"}


def fake_git(*args, **kwargs):
    return SimpleNamespace(returncode=0 if args[-2:] == ("cut", "cut") else 1, stdout="", stderr="")


def rows_file(path, rows):
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))


def run_reviewed(team, name):
    cl.main([str(team.manifest), "reviewed", name])


def assert_refused(team, name):
    with contextlib.redirect_stderr(io.StringIO()) as err:
        try:
            run_reviewed(team, name)
        except SystemExit as exc:
            assert exc.code != 0, "refusal exited successfully"
        except KeyError as exc:
            raise AssertionError(f"{name} raised {exc!r} instead of refusing Stage 5 review") from exc
        else:
            raise AssertionError(f"{name} was accepted without Stage 5 eligibility")
    assert name in err.getvalue() and "Stage 5" in err.getvalue(), f"unexpected refusal: {err.getvalue()!r}"


def test_is_stage5_record_requires_all_keys():
    assert cl.is_stage5_record({"wo": None, "seq": None, "state": None}) is True
    for row in ({}, {"wo": "a", "seq": 1}, {"wo": "a", "state": "pending"},
                {"seq": 1, "state": "pending"}, VERDICT):
        assert cl.is_stage5_record(row) is False, f"accepted {row!r}"


def test_review_records_ignore_v51_verdict():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        cutover(team)
        (team.dir / "reviews" / "old-verdict.json").write_text(json.dumps(VERDICT))
        expected = save_review(team, "w")
        try:
            result = cl.review_records(team)
        except KeyError as exc:
            raise AssertionError(f"v5.1 verdict was treated as a Stage 5 record: {exc}") from exc
        assert result == {"w": expected}, f"unexpected records: {result!r}"


def test_reviews_due_ignores_v51_verdict():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        cutover(team)
        (team.dir / "reviews" / "old-verdict.json").write_text(json.dumps(VERDICT))
        save_review(team, "w")
        try:
            due = cl.reviews_due(team)
        except KeyError as exc:
            raise AssertionError(f"v5.1 verdict broke reviews_due: {exc}") from exc
        assert due == ["w"], f"unexpected due list: {due!r}"


def test_unreviewed_up_to_ignores_v51_verdict():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        cutover(team)
        (team.dir / "reviews" / "old-verdict.json").write_text(json.dumps(VERDICT))
        save_review(team, "w")
        rows_file(team.dir / "landed.log", [{"hash": "new", "wos": ["w"]}])
        with patch.object(cl, "git", return_value=SimpleNamespace(returncode=0)):
            try:
                result = cl.unreviewed_up_to(team, "target")
            except KeyError as exc:
                raise AssertionError(f"v5.1 verdict broke unreviewed_up_to: {exc}") from exc
        assert result == [], f"unexpected pre-cut list: {result!r}"


def test_handoff_preserves_v51_verdict():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        cutover(team)
        (team.dir / "reviews" / "w.json").write_text(json.dumps(VERDICT))
        with patch.object(cl, "git", side_effect=fake_git), patch.object(cl, "out", return_value="cut"):
            try:
                cl.hand_to_review(team, [rec("w")])
            except KeyError as exc:
                raise AssertionError(f"v5.1 verdict blocked handoff: {exc}") from exc
        row = review(team, "w")
        assert row.get("v51") == VERDICT, f"old verdict not preserved: {row!r}"
        assert row["state"] == "reviewed", f"wrong Stage 5 state: {row!r}"


def test_reviewed_refuses_v51_verdict_without_round():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        cutover(team)
        path = team.dir / "reviews" / "w.json"
        path.write_text(json.dumps(VERDICT))
        original = path.read_text()
        with patch.object(cl, "Team", return_value=team), patch.dict(os.environ, {"CODETEAM_SESSION": "Kong"}), \
                patch.object(cl, "kong_changelog"), patch.object(cl, "out", return_value="cut"):
            assert_refused(team, "w")
        assert path.read_text() == original, "refused verdict was modified"


def test_rechecked_landings_selects_complete_truthy_rows():
    rows = [{"hash": "h1", "wos": ["a"], "recheck": True},
            {"hash": "h2", "wos": ["b"], "recheck": False}, {"hash": "h3", "wos": ["c"]},
            {"wos": ["d"], "recheck": True}, {"time": "t", "after_landing_error": "x"}]
    assert cl.rechecked_landings(rows) == {"a"}


def test_automatic_review_reason_respects_recheck():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        with patch.object(cl, "git", side_effect=fake_git):
            assert cl.automatic_review_reason(team, rec("ordinary"), "cut", rechecked=False) == \
                "landed before the Stage 5 cut-over cut"
            assert cl.automatic_review_reason(team, rec("ordinary"), "cut", rechecked=True) is None
            for wo in ("docs-x", "revert-y"):
                assert cl.automatic_review_reason(team, rec(wo), "cut", rechecked=True) == \
                    "made by codeteam-land: a docs pass, Kong's changelog line or a revert; nothing to review"


def test_handoff_precut_without_recheck_is_reviewed():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        cutover(team)
        rows_file(team.dir / "landed.log", [{"hash": "cut", "wos": ["old"], "recheck": False}])
        with patch.object(cl, "git", side_effect=fake_git), patch.object(cl, "out", return_value="cut"):
            cl.hand_to_review(team, [rec("old")])
        row = review(team, "old")
        assert (row["state"], row["by"], row["reason"]) == \
            ("reviewed", "codeteam-land", "landed before the Stage 5 cut-over cut")
        team.notify.assert_not_called()


def test_handoff_precut_rechecked_is_pending_and_requested():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        cutover(team)
        rows_file(team.dir / "landed.log", [{"time": "t", "after_landing_error": "x"},
                                            {"hash": "cut", "wos": ["old"], "recheck": True}])
        with patch.object(cl, "git", side_effect=fake_git), patch.object(cl, "out", return_value="cut"):
            cl.hand_to_review(team, [rec("old")])
        row = review(team, "old")
        assert (row["state"], row["by"]) == ("pending", None), f"wrong handoff: {row!r}"
        assert team.notify.call_count == 1
        to, kind, text = team.notify.call_args.args
        assert (to, kind) == ("Kong", "REQUEST") and "1. old" in text
        assert json.loads((team.dir / "reviews" / "request.json").read_text())["wos"] == ["old"]


def test_complete_recheck_marks_stage5():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        row = {"wo": "w", "set": ["w"]}
        rows_file(team.dir / "recheck.jsonl", [row])
        with patch.object(cl, "after_landing"), patch.object(cl, "landed_rec", return_value=rec("w")):
            cl.complete_recheck(team, row, "finished")
        result = json.loads((team.dir / "recheck.jsonl").read_text())
        assert result.get("done") == "finished" and result.get("stage5") is True, f"wrong row: {result!r}"


def test_mark_recheck_done_default_has_no_stage5_key():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        rows_file(team.dir / "recheck.jsonl", [{"wo": "w"}])
        cl._mark_recheck_done_unlocked(team, 0, "finished")
        result = json.loads((team.dir / "recheck.jsonl").read_text())
        assert result == {"wo": "w", "done": "finished"}


def test_rechecks_settled_excludes_stage5_and_bad_rows():
    rows = [{"wo": "a", "done": "t"}, {"wo": "b", "done": "t", "stage5": True}, {"wo": "c"},
            {"wo": "d", "set": ["d", "e"], "done": "t"}, {"bad": "x", "done": "unreadable"}]
    assert cl.rechecks_settled(rows) == {"a", "d", "e"}


def test_unreviewed_landed_precut_rechecks_and_settled():
    rows = [{"hash": "old1", "wos": ["norecheck"]}, {"hash": "old2", "wos": ["rc-pending"], "recheck": True},
            {"hash": "old3", "wos": ["rc-reviewed"], "recheck": True},
            {"hash": "old4", "wos": ["rc-settled"], "recheck": True},
            {"hash": "old5", "wos": ["rc-open", "rc-pending"], "recheck": True},
            {"hash": "unrelated", "wos": ["outside"], "recheck": True}, {"wos": ["nohash"]}]
    reviews = {"norecheck": {"state": "pending"}, "rc-pending": {"state": "pending"},
               "rc-reviewed": {"state": "reviewed, fixes open"}}
    ancestor = lambda a, b: (b == "cut" and a.startswith("old")) or (b == "target" and a.startswith("old"))
    result = cl.unreviewed_landed(rows, reviews, "cut", "target", ancestor, settled={"rc-settled"})
    assert result == ["rc-pending", "rc-open"], f"wrong outstanding list: {result!r}"


def test_unreviewed_up_to_uses_settled_rechecks():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        cutover(team)
        rows_file(team.dir / "landed.log", [{"hash": "old1", "wos": ["pending"], "recheck": True},
                                            {"hash": "old2", "wos": ["settled"], "recheck": True},
                                            {"hash": "old3", "wos": ["stage5"], "recheck": True}])
        rows_file(team.dir / "recheck.jsonl", [{"wo": "settled", "done": "t"},
                                              {"wo": "stage5", "done": "t", "stage5": True}])
        save_review(team, "pending")

        def git(repo, command, flag, ancestor, descendant, check):
            return SimpleNamespace(returncode=0 if ancestor.startswith("old") and descendant in ("cut", "target") else 1)

        with patch.object(cl, "git", side_effect=git):
            result = cl.unreviewed_up_to(team, "target")
            assert result == ["pending", "stage5"], f"wrong pending list: {result!r}"
            save_review(team, "pending", "reviewed")
            result = cl.unreviewed_up_to(team, "target")
            assert result == ["stage5"], f"reviewed work still pending: {result!r}"


def test_pre_cutover_round_latest_and_invalid_times():
    rounds = [{"n": 1, "time": "2026-11-10T09:00:00-06:00", "reviewed": {}},
              {"n": 2, "time": "2026-11-10T11:00:00-06:00", "reviewed": {"Kong": "old"}},
              {"n": 3, "time": "2026-11-10T13:00:00-06:00", "reviewed": {}}]
    assert cl.pre_cutover_round({"rounds": rounds}, CUT_TIME) == rounds[1]
    assert cl.pre_cutover_round({"rounds": [rounds[2]]}, CUT_TIME) is None
    assert cl.pre_cutover_round({"rounds": []}, CUT_TIME) is None
    assert cl.pre_cutover_round({"rounds": rounds}, "now") is None
    assert cl.pre_cutover_round({"rounds": [{"time": "2026-11-10T09:00:00"}]}, CUT_TIME) is None
    assert cl.pre_cutover_round({"rounds": [{"time": "bad"}]}, CUT_TIME) is None


def feature_rounds():
    return [{"n": 1, "time": "2026-11-10T09:00:00-06:00", "wos": ["one"], "reviewed": {}},
            {"n": 2, "time": "2026-11-10T11:00:00-06:00", "wos": ["two", "three"], "reviewed": {}},
            {"n": 3, "time": "2026-11-10T13:00:00-06:00", "wos": ["four"], "reviewed": {}}]


def test_reviewed_closes_latest_precut_feature_round():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        cutover(team)
        cl.save_feature(team, {"feature": "feat", "rounds": feature_rounds()})
        with patch.object(cl, "Team", return_value=team), patch.dict(os.environ, {"CODETEAM_SESSION": "Kong"}), \
                patch.object(cl, "kong_changelog") as changelog, patch.object(cl, "now", return_value="review-time"), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            try:
                run_reviewed(team, "feat")
            except SystemExit as exc:
                raise AssertionError(f"pre-cut round was refused: {exc}") from exc
        rounds = cl.load_feature(team, "feat")["rounds"]
        assert rounds[1]["reviewed"] == {"Kong": "review-time"}
        assert rounds[0]["reviewed"] == {} and rounds[2]["reviewed"] == {}
        changelog.assert_called_once_with(team, "feat-2", ["two", "three"])
        assert "feature feat round 2: reviewed by Kong" in output.getvalue()


def test_reviewed_refuses_postcut_feature_round():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        cutover(team)
        rounds = [feature_rounds()[2]]
        cl.save_feature(team, {"feature": "feat", "rounds": rounds})
        with patch.object(cl, "Team", return_value=team), patch.dict(os.environ, {"CODETEAM_SESSION": "Kong"}), \
                patch.object(cl, "kong_changelog") as changelog:
            assert_refused(team, "feat")
        assert cl.load_feature(team, "feat")["rounds"] == rounds
        changelog.assert_not_called()


def test_reviewed_retries_already_reviewed_precut_round():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        cutover(team)
        rounds = feature_rounds()
        rounds[1]["reviewed"]["Kong"] = "old-review"
        cl.save_feature(team, {"feature": "feat", "rounds": rounds})
        with patch.object(cl, "Team", return_value=team), patch.dict(os.environ, {"CODETEAM_SESSION": "Kong"}), \
                patch.object(cl, "kong_changelog") as changelog, patch.object(cl, "now", return_value="review-time"):
            try:
                run_reviewed(team, "feat")
            except SystemExit as exc:
                raise AssertionError(f"pre-cut retry was refused: {exc}") from exc
        assert cl.load_feature(team, "feat")["rounds"][1]["reviewed"]["Kong"] == "review-time"
        changelog.assert_called_once_with(team, "feat-2", ["two", "three"])


def test_stage5_record_takes_precedence_over_precut_feature_round():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        cutover(team)
        save_review(team, "feat")
        rounds = feature_rounds()
        cl.save_feature(team, {"feature": "feat", "rounds": rounds})
        with patch.object(cl, "Team", return_value=team), patch.dict(os.environ, {"CODETEAM_SESSION": "Kong"}), \
                patch.object(cl, "kong_changelog") as changelog, patch.object(cl, "now", return_value="review-time"):
            run_reviewed(team, "feat")
        assert (review(team, "feat")["state"], review(team, "feat")["by"]) == ("reviewed", "Kong")
        changelog.assert_called_once_with(team, "feat", ["feat"])
        assert cl.load_feature(team, "feat")["rounds"] == rounds


def test_land_with_one_option_adds_all_members():
    with patch.object(cl, "Team", return_value=object()), patch.object(cl, "cmd_land") as land:
        cl.main(["m", "land", "a", "--with", "b", "c"])
    assert land.call_args.args[1].with_ == ["b", "c"]


def test_land_repeated_with_adds_members():
    with patch.object(cl, "Team", return_value=object()), patch.object(cl, "cmd_land") as land:
        cl.main(["m", "land", "a", "--with", "b", "--with", "c"])
    assert land.call_args.args[1].with_ == ["b", "c"], f"lost members: {land.call_args.args[1].with_!r}"


def test_land_without_with_has_no_members():
    with patch.object(cl, "Team", return_value=object()), patch.object(cl, "cmd_land") as land:
        cl.main(["m", "land", "a"])
    assert not land.call_args.args[1].with_


def test_land_duplicate_repeated_with_is_refused():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        with patch.object(cl, "Team", return_value=team), patch.object(cl, "git", side_effect=AssertionError("real git forbidden")), \
                contextlib.redirect_stderr(io.StringIO()) as err:
            try:
                cl.main(["m", "land", "a", "--with", "b", "--with", "b"])
            except SystemExit as exc:
                assert exc.code != 0
            else:
                raise AssertionError("duplicate work order was accepted")
        assert "more than once" in err.getvalue(), f"wrong refusal: {err.getvalue()!r}"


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
