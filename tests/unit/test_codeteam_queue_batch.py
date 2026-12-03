import contextlib
import copy
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import codeteam_queue_batch
from codeteam_queue_batch import queue_batch


class CheckoutFailed(Exception):
    def __init__(self, M, error):
        super().__init__(error)
        self.M = M
        self.error = error


def fake_batch_tree(base, entries, merge_one, conflict):
    kept = []
    for key, members in entries:
        previous = base
        for wo, tip in members:
            base, files = merge_one(base, wo, tip)
            if base is None:
                conflict(key, files, wo)
                base = previous
                break
        else:
            kept.append(key)
    return base, kept


@pytest.fixture
def fixture(tmp_path):
    queue = tmp_path / "queue"
    queue.mkdir()
    paths = [queue / "01.json", queue / "02.json"]
    entries = [
        {"wo": "a", "wos": ["a", "a2"], "tip": "ta", "tips": [["a", "ta"], ["a2", "ta2"]],
         "base": "base", "zones": ["A"], "files": ["src/a", "shared"], "integration": "owed", "review": "land"},
        {"wo": "b", "wos": ["b"], "tip": "tb", "base": "base", "zones": ["B"],
         "files": ["shared", "src/b"], "integration": "owed", "review": "land"},
    ]
    for path, entry in zip(paths, entries):
        path.write_text(json.dumps(entry))
    records = {wo: {"wo": wo, "zone": zone, "queued": "now", "stage2": []}
               for wo, zone in (("a", "A"), ("a2", "A"), ("b", "B"))}
    saves, landed, runs = [], [], []
    state = {"checkout": None, "fail": None, "conflict": None, "compile_fail": False, "skip": None, "text": "src/b.py:7: AssertionError"}
    tree = tmp_path / "itest"
    (tree / "src").mkdir(parents=True)
    (tree / "src/b.py").write_text("line\n" * 7)
    team = SimpleNamespace(dir=tmp_path, repo=tmp_path / "repo", landing="landing", integration="integration",
                           manifest=tmp_path / "team.toml", v55=False,
                           wo=lambda wo: records[wo], save_wo=lambda rec: saves.append(copy.deepcopy(rec)),
                           notify=Mock(), log=Mock())

    def out(repo, *args):
        assert repo == team.repo
        if args == ("rev-parse", "refs/heads/integration"):
            return "integ"
        if args[:2] == ("diff", "-U0"):
            return {"integ...ta": '--- a/a.py\n+++ b/a.py\n@@ -1 +1 @@\n+x\n',
                    "integ...ta2": '--- a/a2.py\n+++ b/a2.py\n@@ -1 +1 @@\n+x\n',
                    "integ...tb": '--- a/src/b.py\n+++ b/src/b.py\n@@ -7 +7 @@\n+x\n',
                    "integ...tc": '--- a/src/c.py\n+++ b/src/c.py\n@@ -1 +1 @@\n+x\n'}[args[2]]
        raise AssertionError(args)

    def checkout(team_, commit):
        assert team_ is team
        state["checkout"] = commit
        return tmp_path / "itest"

    def merge(team_, base, current, rec, tip):
        if state["conflict"] and rec["wo"] == state["conflict"][0]:
            return None, state["conflict"][1]
        return current + "+" + tip, []

    def steps(team_, tree, zones, files):
        runs.append((state["checkout"], set(zones), set(files)))
        return [("compile A", "compile")], [("tests A", "test")]

    def results(tree, steps_, env, **kwargs):
        group = kwargs.get("group")
        return [{"name": name, "outcome": "SKIPPED" if group == state["skip"] else "FAIL" if
                 (group == "compile" and state["compile_fail"]) or
                 (group == "integration" and state["fail"] and state["fail"] in state["checkout"].split("+"))
                 else "PASS", "seconds": 1,
                 "group": group, "text": state["text"]} for name, _ in steps_]

    def keep_logs(team_, commit, rows):
        for row in rows:
            row.pop("text", None)
            if row["outcome"] == "FAIL":
                row.update(failing=["test_failure"], log="/logs/failure.log")

    def stage_record(rows, group=None):
        return [{"step": row["name"], "result": row["outcome"].lower(), "seconds": 1, "group": group}
                for row in rows]

    def land_entry(team_, path):
        entry = json.loads(path.read_text())
        landed.append((entry["wo"], copy.deepcopy(saves)))
        path.unlink()
        return 0

    def send_back(wos, landing, commit, rows, frames):
        failures = [row for row in rows if row["outcome"] == "FAIL"]
        return " ".join([*wos, landing, commit[:10], str(frames)] +
                        [f"{r['name']} {r['failing'][0]} {r['log']}" for r in failures])

    def recheck_at(lock, checkout_, run, failure, failed):
        with lock:
            try:
                tree = checkout_()
            except failure as exc:
                return failed(exc)
            return run(tree)

    land = SimpleNamespace(
        Lock=lambda *args: contextlib.nullcontext(), itest_lock=lambda *args: contextlib.nullcontext(),
        itest_checkout=Mock(side_effect=checkout), CheckoutFailed=CheckoutFailed, recheck_at=recheck_at,
        recheck_steps=Mock(side_effect=steps), step_results=Mock(side_effect=results),
        keep_recheck_logs=Mock(side_effect=keep_logs), team_env=Mock(return_value={}),
        stage2_record=Mock(side_effect=stage_record), slow_tests_flag=Mock(return_value={"total_s": 901}),
        report_slow_tests=Mock(), test_run_s=Mock(return_value=1000.0),
        is_test_step=Mock(), step_run_seconds=Mock(),
        merge_landing_member=Mock(side_effect=merge), landing_conflict=Mock(),
        conflicting_landings=Mock(return_value=["prior"]), land_entry=Mock(side_effect=land_entry),
        out=Mock(side_effect=out), now=Mock(return_value="finished"),
        zone_session=lambda team_, zone: "Coord-" + zone,
        stage_admit=lambda *args, **kwargs: contextlib.nullcontext(),
        CONFLICT=2, REFUSED=5,
        keep_stage2_records=Mock(side_effect=lambda folder, key, rows: [dict(row, kept=key) for row in rows]),
        failing_test_names=Mock(return_value=["test_failure"]),
        batch_tree=fake_batch_tree, integration_send_back=Mock(side_effect=send_back),
        entry_members=lambda e: [(w, t) for w, t in e["tips"]] if "tips" in e else [(e["wo"], e["tip"])])
    return SimpleNamespace(team=team, land=land, paths=paths, records=records, saves=saves,
                           landed=landed, runs=runs, state=state)


# The batch's stage record names its own team; that another team's record leaves this queue unwaited is land's
# running_batch_wos, proved by its running-other-team row (tests/unit/land-v55-queue-says-why.py).
def test_queue_batch_stage_admission_team(fixture):
    f = fixture
    f.land.stage_admit = Mock(side_effect=lambda *args, **kwargs: contextlib.nullcontext())

    assert queue_batch(f.team, f.paths, f.land) is True
    f.land.stage_admit.assert_called_once()
    args, kwargs = f.land.stage_admit.call_args
    assert args == ("Stage 2", "integration step of a, a2, b")
    assert kwargs.get("team") == str(f.team.manifest)
    assert "holds" not in kwargs


def test_whole_batch_passes_and_saves_rows_before_landing_in_order(fixture):
    f = fixture
    f.records["a"]["stage2_tests_s"] = 1200.0
    f.records["a2"]["stage2_tests_s"] = 400.0
    assert queue_batch(f.team, f.paths, f.land) is True
    assert [name for name, _ in f.landed] == ["a", "b"]
    assert f.runs == [("integ+ta+ta2+tb", {"A", "B"}, {"src/a", "src/b", "shared"})]
    saved_before_first_land = {row["wo"]: row for row in f.landed[0][1]}
    for wo in ("a", "a2", "b"):
        assert saved_before_first_land[wo]["stage2"] == [
            {"step": "compile A", "result": "pass", "seconds": 1, "group": "compile", "kept": "batch-integ+ta+t"},
            {"step": "tests A", "result": "pass", "seconds": 1, "group": "integration", "kept": "batch-integ+ta+t"}]
    assert {wo: saved_before_first_land[wo].get("stage2_tests_s") for wo in ("a", "a2", "b")} == {
        "a": 1200.0, "a2": 1000.0, "b": 1000.0}
    f.land.keep_recheck_logs.assert_called_once()


def test_entry_after_the_sent_back_one_still_lands(fixture):
    f = fixture
    path_c = f.paths[0].parent / "03.json"
    path_c.write_text(json.dumps({"wo": "c", "tip": "tc", "base": "base", "zones": ["C"],
                                  "files": ["src/c.py"], "review": "land", "integration": "owed"}))
    f.paths.append(path_c)
    f.records["c"] = {"wo": "c", "zone": "C", "queued": "now", "stage2": []}
    f.state["fail"] = "tb"
    assert queue_batch(f.team, f.paths, f.land) is True
    assert [name for name, _ in f.landed] == ["a", "c"]
    assert "queued" not in f.records["b"]


def test_unmatched_batch_failure_lands_every_entry_and_opens_finding(fixture):
    f = fixture
    f.state["fail"] = "tb"
    original_out = f.land.out.side_effect
    f.land.out.side_effect = lambda repo, *args: ('' if args[:2] == ("diff", "-U0")
                                                 else original_out(repo, *args))
    f.land.FindingsLock = lambda team: contextlib.nullcontext()
    f.land.all_findings = Mock(return_value=[])
    f.land.landed_rec = lambda team, wo: f.records[wo]
    f.land.feature_of = lambda rec: "feature"
    findings = []
    f.land.load_findings = lambda team, feature: findings
    f.land.save_findings = Mock()
    f.land.is_test_step = lambda name: name.startswith("tests ")
    f.land.step_owner = lambda team, name: "A"
    f.land.integration_send_back.side_effect = lambda wos, integration, commit, rows, frames=None: str(frames)
    assert queue_batch(f.team, f.paths, f.land) is True
    assert len(f.runs) == 1
    assert [name for name, _ in f.landed] == ["a", "b"]
    assert len(findings) == 1
    assert findings[0]["test"] == "tests A"
    assert findings[0]["wos"] == ["a", "a2", "b"]
    assert "FIX-FORWARD" in f.team.notify.call_args.args[2]


def test_matched_entry_is_sent_back_with_batch_results_and_other_entry_lands(fixture):
    f = fixture
    f.state["fail"] = "tb"
    assert queue_batch(f.team, f.paths, f.land) is True
    assert [name for name, _ in f.landed] == ["a"]
    assert not f.paths[1].exists()
    assert "queued" not in f.records["b"]
    assert f.records["b"]["stage2"][-1]["result"] == "fail"
    f.team.notify.assert_called_once()
    recipient, kind, text = f.team.notify.call_args.args
    assert (recipient, kind) == ("Coord-B", "REQUEST")
    assert all(s in text for s in ("b", "tests A", "test_failure", "/logs/failure.log"))
    assert f.team.log.call_args.args[0]["result"] == "integration failed"
    assert [commit for commit, _, _ in f.runs] == ["integ+ta+ta2+tb"]
    assert f.records["b"]["stage2"][-1]["kept"] == "batch-integ+ta+t"
    assert "src/b.py" in text
    assert f.land.integration_send_back.call_args.args[1] == "integration"
    assert "integration" in text
    f.land.report_slow_tests.assert_called_once()
    args = f.land.report_slow_tests.call_args.args
    assert args[0] is f.team and args[1] == {"total_s": 901}
    assert args[3] == "Stage 2"
    assert args[4] == {"wo": "a", "zone": "A", "stage": 2, "commit": "integ+ta+ta2+tb"}
    assert set(args[5]) == {"src/a", "src/b", "shared"}


@pytest.mark.parametrize("incomplete", [["test_failure"], []], ids=["incomplete", "complete"])
def test_failing_step_callee_results(fixture, monkeypatch, incomplete):
    f = fixture
    f.state["fail"] = "tb"
    monkeypatch.setattr(codeteam_queue_batch, "failing_test_callees",
                        Mock(return_value=[[["src/b.py", None]], incomplete]))
    verdict = Mock(return_value=True)
    monkeypatch.setattr(codeteam_queue_batch, "batch_verdict", verdict)
    assert queue_batch(f.team, f.paths, f.land) is True
    result = verdict.call_args.args[3]["results"][1]
    assert result["frames"] == [["src/b.py", 7], ["src/b.py", None]]
    if incomplete:
        assert result["callees_incomplete"] == ["test_failure"]
    else:
        assert "callees_incomplete" not in result


@pytest.mark.parametrize("wo, files, landed, run, index, members, causes", [
    ("a2", ["bad.py"], ["b"], ("integ+tb", {"B"}, {"shared", "src/b"}), 0, ["a", "a2"], ["prior"]),
    ("b", ["shared"], ["a"], ("integ+ta+ta2", {"A"}, {"src/a", "shared"}), 1, ["b"], ["prior", "a", "a2"]),
], ids=["member-conflict-sends-entry-back", "later-entry-cites-earlier-batch-entries"])
def test_conflicting_entry_goes_back_and_the_rest_is_tested_and_landed(fixture, wo, files, landed, run, index,
                                                                       members, causes):
    f = fixture
    f.state["conflict"] = (wo, files)
    assert queue_batch(f.team, f.paths, f.land) is True
    assert [name for name, _ in f.landed] == landed
    assert f.runs == [run]
    f.land.conflicting_landings.assert_called_once_with(f.team, "base", "integ", files)
    f.land.landing_conflict.assert_called_once()
    args = f.land.landing_conflict.call_args.args
    assert args[0:2] == (f.team, f.paths[index])
    assert [r["wo"] for r in args[2]] == members
    assert args[3:] == (files, wo, causes)


@pytest.mark.parametrize("code, expected, landed, path_count", [
    (2, True, ["b"], 2), (5, False, [], 1),
], ids=["conflict-continues", "refusal-stops"])
def test_landing_result(fixture, code, expected, landed, path_count):
    f = fixture
    original = f.land.land_entry.side_effect
    f.land.land_entry.side_effect = lambda team, path: code if path == f.paths[0] else original(team, path)
    assert queue_batch(f.team, f.paths, f.land) is expected
    assert [name for name, _ in f.landed] == landed
    assert [call.args[1] for call in f.land.land_entry.call_args_list] == f.paths[:path_count]


@pytest.mark.parametrize("first, second", [
    (["A", "C", "D", "E", "F"], ["B"]),
], ids=["nonmatching-first"])
def test_slow_report_selects_matching_source(fixture, first, second):
    f = fixture
    for path, zones in zip(f.paths, (first, second)):
        entry = json.loads(path.read_text())
        entry["zones"] = zones
        path.write_text(json.dumps(entry))
    f.land.slow_tests_flag.return_value = {"total_s": 1200, "limit_s": 900, "steps": [
        {"step": "tests B (src/b)", "run_s": 800, "queued_s": 0},
        {"step": "tests A (src/a)", "run_s": 400, "queued_s": 0},
    ]}

    def owner(team, name):
        assert team is f.team
        return {"tests B (src/b)": "B", "tests A (src/a)": "A"}[name]

    f.land.step_owner = Mock(side_effect=owner)
    assert queue_batch(f.team, f.paths, f.land) is True
    f.land.report_slow_tests.assert_called_once()
    args = f.land.report_slow_tests.call_args.args
    assert args[2] == "a, a2, b"
    assert set(args[5]) == {"src/a", "src/b", "shared"}
    assert args[4] == {"wo": "b", "zone": "B", "stage": 2, "commit": "integ+ta+ta2+tb"}
    f.land.step_owner.assert_called_once_with(f.team, "tests B (src/b)")


def test_compile_failure_never_runs_integration_steps(fixture):
    f = fixture
    f.state["compile_fail"] = True
    assert queue_batch(f.team, f.paths, f.land) is True
    assert f.land.step_results.call_args_list
    assert all(call.kwargs.get("group") == "compile" for call in f.land.step_results.call_args_list)
    assert [name for name, _ in f.landed] == ["a"]
    assert not f.paths[1].exists()


@pytest.mark.parametrize("skip", ["compile", "integration"])
def test_skipped_step_is_no_failure(fixture, skip):
    f = fixture
    f.state["skip"] = skip
    assert queue_batch(f.team, f.paths, f.land) is True
    assert [call.kwargs.get("group") for call in f.land.step_results.call_args_list] == ["compile", "integration"]
    assert [name for name, _ in f.landed] == ["a", "b"]
    f.land.integration_send_back.assert_not_called()


def test_entry_held_while_its_group_ran_is_not_landed(fixture):
    f = fixture
    def hold_b(team_, commit, rows):
        entry = json.loads(f.paths[1].read_text())
        f.paths[1].write_text(json.dumps(entry | {"hold": True}))
    f.land.keep_recheck_logs = Mock(side_effect=hold_b)
    assert queue_batch(f.team, f.paths, f.land) is True
    assert [name for name, _ in f.landed] == ["a"]
    assert f.paths[1].exists()


def failing_checkout(f):
    f.land.itest_checkout = Mock(side_effect=CheckoutFailed("integ+ta+ta2+tb", "fatal: index.lock exists"))


@pytest.mark.parametrize("episode", ["first", "repeat", "recovered"], ids=["first", "repeat", "recovered"])
def test_checkout_failure_episode(fixture, episode):
    f = fixture
    working = f.land.itest_checkout
    failing_checkout(f)
    assert queue_batch(f.team, f.paths, f.land) is False
    if episode == "first":
        assert f.landed == []
        assert all(path.exists() for path in f.paths)
        assert all(rec["queued"] == "now" and rec["stage2"] == [] for rec in f.records.values())
        f.land.integration_send_back.assert_not_called()
        f.land.step_results.assert_not_called()
        f.land.itest_checkout.assert_called_once()
        f.team.notify.assert_called_once()
        recipient, kind, text = f.team.notify.call_args.args
        assert (recipient, kind) == ("Coord-orc", "NOTE")
        assert all(s in text for s in ("a, a2, b", "fatal: index.lock exists"))
        assert (f.team.dir / "queue-batch-checkout.json").exists()
    elif episode == "repeat":
        assert queue_batch(f.team, f.paths, f.land) is False
        f.team.notify.assert_called_once()
        assert f.landed == []
    else:
        f.land.itest_checkout = working
        assert queue_batch(f.team, f.paths, f.land) is True
        assert [name for name, _ in f.landed] == ["a", "b"]
        assert not (f.team.dir / "queue-batch-checkout.json").exists()
