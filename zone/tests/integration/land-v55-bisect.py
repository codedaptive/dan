"""Core validation joins actual land_v55 bisect and finding routing without moving the base."""
import importlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

import pytest

setup = importlib.import_module("land-v55-setup")

ROOT = Path(__file__).resolve().parents[3]
SEED = tempfile.TemporaryDirectory(prefix="land-v55-bisect-seed-", dir=ROOT)
SEED_REPO = Path(SEED.name) / "repo"
SEED_REPO.mkdir(parents=True)


environment = setup.environment


cl = setup.load_entry("cl_v55_bisect", run=None, env=environment(Path(SEED.name) / "load-home"), clear=True, register=True)
import codeteam_jj as jj

P = "p" * 40
C1 = "1" * 40
C2 = "2" * 40
C3 = "3" * 40
TIER = {"host": "h", "path": "p", "suite": "s"}


def fails(name, C):
    """A Stage 6 finding's base `what`: the test, C's c10 and its log on remote host h (D571)."""
    return f"{name} fails in validation at C {C[:10]}; log: h:~/land-check-logs/{C}.log"


@pytest.fixture
def validation(monkeypatch):
    with tempfile.TemporaryDirectory(prefix="case-", dir=SEED.name) as tmp:
        root = Path(tmp)
        repo = root / "repo"
        shutil.copytree(SEED_REPO, repo)
        home = root / "home"
        home.mkdir()
        manifest = root / "team.toml"
        manifest.write_text(f'repo = "{repo}"\nworktree_root = "{root / "team"}"\n'
                            '[land]\nv55 = true\n'
                            '[[lanes]]\nname = "app"\npath = "app"\n'
                            '[[lanes]]\nname = "web"\npath = "web"\n')
        with patch.dict(os.environ, environment(home), clear=True):
            team = cl.Team(manifest)
            team.notify = Mock()
            jj_calls = []
            monkeypatch.setattr(jj, "subprocess", SimpleNamespace(
                run=Mock(side_effect=lambda *args, **kwargs: jj_calls.append((args, kwargs))),
                DEVNULL=subprocess.DEVNULL))
            git = Mock()
            monkeypatch.setattr(cl, "git", git)
            # These cases are about bisect routing: the load-failure sort's history check (changed_since, a git diff)
            # answers "unknown", so every failure is real and is filed, and validation itself makes no git call.
            monkeypatch.setattr(cl, "changed_since", lambda team, P, C: None)
            monkeypatch.setattr(cl, "ssh", lambda *args, **kwargs: SimpleNamespace(returncode=1, stdout="", stderr=""))
            commits, logs, results = [], [], {}

            def check(team, tier, commit, stage, disk, log=None):
                assert tier == TIER
                assert stage == "validation"
                assert disk is cl.disk_check
                commits.append(commit)
                logs.append(log)
                result, names = results[commit].pop(0)
                return {"hash": commit, "result": result, "tail": f"FAILED ZONES: {names}",
                        "seconds": 1, "time": "t"}

            monkeypatch.setattr(cl, "check_at", check)
            yield SimpleNamespace(team=team, manifest=manifest, commits=commits, logs=logs, results=results,
                                  jj_calls=jj_calls, git=git)


def published(ctx, rows):
    (ctx.team.dir / "v55-published.jsonl").write_text("".join(
        json.dumps({"time": "t", "commit": commit, "change_id": change, "zone": zone,
                    **({"landed": landed[0]} if landed else {})}) + "\n"
        for commit, change, zone, *landed in rows))


def passing(ctx, commit=P):
    (ctx.team.dir / "validation-results.jsonl").write_text(json.dumps(
        {"time": "earlier", "commit": commit, "result": "pass", "seconds": 1,
         "tests": [{"name": "suite", "result": "pass", "seconds": 1}]}) + "\n")


def setup_skipped(ctx):
    published(ctx, [(P, "change-p", "app"), (C1, "change-one", "app"),
                    (C2, "change-two", "web"), (C3, "change-three", "app")])
    passing(ctx)
    ctx.results.update({C3: [("fail", "web")], C1: [("pass", "")],
                        C2: [("fail", "web"), ("fail", "web")]})


def finding(ctx, zone, what, c10, bisect=None):
    items = cl.load_findings(ctx.team, "validation")
    assert len(items) == 1
    item = items[0]
    assert item["zone"] == zone
    assert item["what"] == what
    if bisect is not None:
        assert item["bisect"] == bisect
    ctx.team.notify.assert_called_once_with(
        f"Coord-{zone}", "REQUEST",
        f"FIX-FORWARD validation#1 | zone {zone} | test web | C {c10} | {what}. "
        + (f"Route as a request for a lead; the fix goes up in the zone's next squash: codeteam-land {ctx.manifest} squash {zone} --fixes validation#1."
           if ctx.team.v55 else
           f"Route as a work order; it lands with codeteam-land {ctx.manifest} land <wo> --fixes validation#1.")
        + ("" if ctx.team.v55 else             # v5.4 only: production D348's note (Bob, Q-48)
           f" If the cause is on landing and not in integration, merge {c10} into the fix tree "
           f"(Bob, Q-48): Stage 3 reviews only the fix's own commits."))
    assert ctx.jj_calls == []
    ctx.git.assert_not_called()


def test_nothing_skipped(validation, capsys):
    published(validation, [(P, "change-p", "app"), (C2, "change-two", "web")])
    passing(validation)
    validation.results[C2] = [("fail", "web")]
    cl.validate_one(validation.team, TIER, C2)
    assert validation.commits == [C2]
    assert capsys.readouterr() == ("", "")
    finding(validation, "web", fails("web", C2), "2222222222")
    assert not (validation.team.dir / "v55-bisect.jsonl").exists()


def test_batch_break_belongs_to_later_member(validation, capsys):
    published(validation, [(P, "change-p", "app"), (C2, "change-one", "app", C1),
                           (C2, "change-two", "web", C2)])
    passing(validation)
    validation.results.update({C2: [("fail", "web")], C1: [("pass", "")]})
    cl.validate_one(validation.team, TIER, C2)
    assert validation.commits == [C2, C1]
    assert capsys.readouterr() == ("bisect pppppppppp..2222222222: 1111111111 pass\n", "")
    finding(validation, "web", fails("web", C2) + "; bisect pppppppppp..2222222222 names 2222222222, squash change-two from zone/web",
            "2222222222", {"from": P, "to": C2, "breaking": C2, "reason": None})


def test_skipped_break_in_older_squash(validation, capsys):
    setup_skipped(validation)
    cl.validate_one(validation.team, TIER, C3)
    assert validation.commits == [C3, C1, C2, C2]
    assert capsys.readouterr() == ("bisect pppppppppp..3333333333: 1111111111 pass\n"
                                  "bisect pppppppppp..3333333333: 2222222222 fail\n"
                                  "bisect pppppppppp..3333333333: 2222222222 fail\n", "")
    finding(validation, "web", fails("web", C3) + "; bisect pppppppppp..3333333333 names 2222222222, squash change-two from zone/web",
            "3333333333", {"from": P, "to": C3, "breaking": C2, "reason": None})
    rows = [json.loads(line) for line in (validation.team.dir / "v55-bisect.jsonl").read_text().splitlines()]
    assert [{k: row[k] for k in ("failed", "from", "commit", "result", "failing")} for row in rows] == [
        {"failed": C3, "from": P, "commit": C1, "result": "pass", "failing": []},
        {"failed": C3, "from": P, "commit": C2, "result": "fail", "failing": ["web"]},
        {"failed": C3, "from": P, "commit": C2, "result": "fail", "failing": ["web"]}]
    assert all(row["time"] for row in rows)
    results = [json.loads(line) for line in (validation.team.dir / "validation-results.jsonl").read_text().splitlines()]
    assert [row["commit"] for row in results] == [P, C3]


def test_different_failure_is_undecided(validation, capsys):
    setup_skipped(validation)
    validation.results[C3] = [("fail", "app web")]
    validation.results[C2] = [("fail", "web")]
    cl.validate_one(validation.team, TIER, C3)
    assert validation.commits == [C3, C1, C2]
    assert capsys.readouterr() == ("bisect pppppppppp..3333333333: 1111111111 pass\n"
                                  "bisect pppppppppp..3333333333: 2222222222 fail\n", "")
    items = cl.load_findings(validation.team, "validation")
    assert [(item["id"], item["test"], item["zone"], item["what"], item["bisect"]) for item in items] == [
        ("validation#1", "app", "app", fails("app", C3) + "; bisect undecided (2222222222 fails differently: web): sent to zone/app, which published C 3333333333", {"from": P, "to": C3, "breaking": None, "reason": "2222222222 fails differently: web"}),
        ("validation#2", "web", "app", fails("web", C3) + "; bisect undecided (2222222222 fails differently: web): sent to zone/app, which published C 3333333333", {"from": P, "to": C3, "breaking": None, "reason": "2222222222 fails differently: web"})]
    assert validation.team.notify.call_args_list == [
        call("Coord-app", "REQUEST", f"FIX-FORWARD validation#1 | zone app | test app | C 3333333333 | {fails('app', C3)}; bisect undecided (2222222222 fails differently: web): sent to zone/app, which published C 3333333333. Route as a request for a lead; the fix goes up in the zone's next squash: codeteam-land {validation.manifest} squash app --fixes validation#1."),
        call("Coord-app", "REQUEST", f"FIX-FORWARD validation#2 | zone app | test web | C 3333333333 | {fails('web', C3)}; bisect undecided (2222222222 fails differently: web): sent to zone/app, which published C 3333333333. Route as a request for a lead; the fix goes up in the zone's next squash: codeteam-land {validation.manifest} squash app --fixes validation#2.")]
    assert validation.jj_calls == []
    validation.git.assert_not_called()


def test_other_failure_counts_as_good(validation, capsys):
    setup_skipped(validation)
    validation.results[C2] = [("fail", "app")]
    cl.validate_one(validation.team, TIER, C3)
    assert validation.commits == [C3, C1, C2]
    assert capsys.readouterr() == ("bisect pppppppppp..3333333333: 1111111111 pass\n"
                                  "bisect pppppppppp..3333333333: 2222222222 fail\n", "")
    finding(validation, "app", fails("web", C3) + "; bisect pppppppppp..3333333333 names 3333333333, squash change-three from zone/app",
            "3333333333", {"from": P, "to": C3, "breaking": C3, "reason": None})
    rows = [json.loads(line) for line in (validation.team.dir / "v55-bisect.jsonl").read_text().splitlines()]
    assert [(row["commit"], row["result"], row["failing"]) for row in rows] == [
        (C1, "pass", []), (C2, "fail", ["app"])]


@pytest.mark.parametrize("break_failures", ["app web", "web"], ids=["old-and-new", "new-only"])
def test_open_old_failure_at_break(validation, capsys, break_failures):
    setup_skipped(validation)
    cl.apply_validation_findings(validation.team, P, [{"name": "app", "result": "fail"}], "earlier")
    validation.team.notify.reset_mock()
    validation.results[C3] = [("fail", "app web")]
    validation.results[C2] = [("fail", break_failures), ("fail", break_failures)]
    cl.validate_one(validation.team, TIER, C3)
    assert validation.commits == [C3, C1, C2, C2]
    assert capsys.readouterr() == ("bisect pppppppppp..3333333333: 1111111111 pass\n"
                                  "bisect pppppppppp..3333333333: 2222222222 fail\n"
                                  "bisect pppppppppp..3333333333: 2222222222 fail\n", "")
    items = cl.load_findings(validation.team, "validation")
    assert [(item["id"], item["test"], item["commits"]) for item in items] == [
        ("validation#1", "app", [P, C3]), ("validation#2", "web", [C3])]
    assert items[1]["zone"] == "web"
    assert items[1]["what"] == fails("web", C3) + "; bisect pppppppppp..3333333333 names 2222222222, squash change-two from zone/web"
    assert items[1]["bisect"] == {"from": P, "to": C3, "breaking": C2, "reason": None}
    validation.team.notify.assert_called_once_with(
        "Coord-web", "REQUEST", f"FIX-FORWARD validation#2 | zone web | test web | C 3333333333 | {fails('web', C3)}; bisect pppppppppp..3333333333 names 2222222222, squash change-two from zone/web. Route as a request for a lead; the fix goes up in the zone's next squash: codeteam-land {validation.manifest} squash web --fixes validation#2.")
    if break_failures == "app web":
        rows = [json.loads(line) for line in (validation.team.dir / "v55-bisect.jsonl").read_text().splitlines()]
        assert [(row["commit"], row["result"], row["failing"]) for row in rows] == [
            (C1, "pass", []), (C2, "fail", ["app", "web"]), (C2, "fail", ["app", "web"])]
    assert validation.jj_calls == []
    validation.git.assert_not_called()


def test_target_and_other_failure_counts_as_bad(validation, capsys):
    setup_skipped(validation)
    validation.results[C2] = [("fail", "app web"), ("fail", "app web")]
    cl.validate_one(validation.team, TIER, C3)
    assert validation.commits == [C3, C1, C2, C2]
    assert capsys.readouterr() == ("bisect pppppppppp..3333333333: 1111111111 pass\n"
                                  "bisect pppppppppp..3333333333: 2222222222 fail\n"
                                  "bisect pppppppppp..3333333333: 2222222222 fail\n", "")
    finding(validation, "web", fails("web", C3) + "; bisect pppppppppp..3333333333 names 2222222222, squash change-two from zone/web",
            "3333333333", {"from": P, "to": C3, "breaking": C2, "reason": None})
    rows = [json.loads(line) for line in (validation.team.dir / "v55-bisect.jsonl").read_text().splitlines()]
    assert [(row["commit"], row["result"], row["failing"]) for row in rows] == [
        (C1, "pass", []), (C2, "fail", ["app", "web"]), (C2, "fail", ["app", "web"])]


def test_confirm_other_failure_fails_differently(validation, capsys):
    setup_skipped(validation)
    validation.results[C2] = [("fail", "web"), ("fail", "app")]
    cl.validate_one(validation.team, TIER, C3)
    assert validation.commits == [C3, C1, C2, C2]
    assert capsys.readouterr() == ("bisect pppppppppp..3333333333: 1111111111 pass\n"
                                  "bisect pppppppppp..3333333333: 2222222222 fail\n"
                                  "bisect pppppppppp..3333333333: 2222222222 fail\n", "")
    finding(validation, "app", fails("web", C3) + "; bisect undecided (2222222222 fails differently: app): sent to zone/app, which published C 3333333333",
            "3333333333", {"from": P, "to": C3, "breaking": None, "reason": "2222222222 fails differently: app"})


@pytest.mark.parametrize("names, shown", [("", "nothing named"), ("suite", "suite")])
def test_unnamed_or_suite_failure_is_undecided(validation, capsys, names, shown):
    setup_skipped(validation)
    validation.results[C1] = [("fail", names)]
    cl.validate_one(validation.team, TIER, C3)
    assert validation.commits == [C3, C1]
    assert capsys.readouterr() == ("bisect pppppppppp..3333333333: 1111111111 fail\n", "")
    reason = f"1111111111 fails differently: {shown}"
    finding(validation, "app", fails("web", C3) + f"; bisect undecided ({reason}): sent to zone/app, which published C 3333333333",
            "3333333333", {"from": P, "to": C3, "breaking": None, "reason": reason})


def test_confirm_pass_is_flaky(validation, capsys):
    setup_skipped(validation)
    validation.results[C2] = [("fail", "web"), ("pass", "")]
    cl.validate_one(validation.team, TIER, C3)
    assert validation.commits == [C3, C1, C2, C2]
    assert capsys.readouterr() == ("bisect pppppppppp..3333333333: 1111111111 pass\n"
                                  "bisect pppppppppp..3333333333: 2222222222 fail\n"
                                  "bisect pppppppppp..3333333333: 2222222222 pass\n", "")
    finding(validation, "app", fails("web", C3) + "; bisect undecided (2222222222 passed when run again: flaky): sent to zone/app, which published C 3333333333",
            "3333333333", {"from": P, "to": C3, "breaking": None, "reason": "2222222222 passed when run again: flaky"})


def test_step_error_is_undecided(validation, capsys):
    setup_skipped(validation)
    validation.results[C1] = [("error", "")]
    cl.validate_one(validation.team, TIER, C3)
    assert validation.commits == [C3, C1]
    assert capsys.readouterr() == ("bisect pppppppppp..3333333333: 1111111111 error\n", "")
    finding(validation, "app", fails("web", C3) + "; bisect undecided (1111111111 could not be validated: error): sent to zone/app, which published C 3333333333",
            "3333333333", {"from": P, "to": C3, "breaking": None, "reason": "1111111111 could not be validated: error"})


def test_no_pass_is_undecided(validation, capsys):
    published(validation, [(C1, "change-one", "web"), (C2, "change-two", "app")])
    validation.results[C2] = [("fail", "web")]
    cl.validate_one(validation.team, TIER, C2)
    assert validation.commits == [C2]
    assert capsys.readouterr() == ("", "")
    finding(validation, "app", fails("web", C2) + "; bisect undecided (no passing validation before C 2222222222): sent to zone/app, which published C 2222222222",
            "2222222222", {"from": None, "to": C2, "breaking": None, "reason": "no passing validation before C 2222222222"})


def test_pass_outside_published_log_searches_all_rows(validation, capsys):
    published(validation, [(C1, "change-one", "web"), (C2, "change-two", "app")])
    passing(validation)
    validation.results.update({C2: [("fail", "web")], C1: [("fail", "web"), ("fail", "web")]})
    cl.validate_one(validation.team, TIER, C2)
    assert validation.commits == [C2, C1, C1]
    assert capsys.readouterr() == ("bisect pppppppppp..2222222222: 1111111111 fail\n"
                                  "bisect pppppppppp..2222222222: 1111111111 fail\n", "")
    finding(validation, "web", fails("web", C2) + "; bisect pppppppppp..2222222222 names 1111111111, squash change-one from zone/web",
            "2222222222", {"from": P, "to": C2, "breaking": C1, "reason": None})


def test_open_finding_does_not_bisect(validation, capsys):
    setup_skipped(validation)
    cl.apply_validation_findings(validation.team, P, [{"name": "web", "result": "fail"}], "earlier")
    validation.team.notify.reset_mock()
    cl.validate_one(validation.team, TIER, C3)
    assert validation.commits == [C3]
    assert capsys.readouterr() == ("", "")
    assert len(cl.load_findings(validation.team, "validation")) == 1
    assert cl.load_findings(validation.team, "validation")[0]["commits"] == [P, C3]
    validation.team.notify.assert_not_called()
    assert not (validation.team.dir / "v55-bisect.jsonl").exists()
    assert validation.jj_calls == []
    validation.git.assert_not_called()


def test_switch_off_does_not_bisect(validation, capsys):
    setup_skipped(validation)
    validation.team.v55 = False
    cl.validate_one(validation.team, TIER, C3)
    assert validation.commits == [C3]
    assert capsys.readouterr() == ("", "")
    finding(validation, "web", fails("web", C3), "3333333333")
    assert not (validation.team.dir / "v55-bisect.jsonl").exists()


@pytest.mark.parametrize("rows, expected", [
    ([(C2, "change-a", "app"), (C2, "change-b", "web")], None),
    ([(C2, "change-b", "web")], "web"),
], ids=["batch", "single"])
def test_published_zone_batch_and_single(validation, rows, expected):
    published(validation, rows)
    assert cl.published_zone(validation.team, C2) == expected


def test_open_batch_finding_without_blame_routes_to_test_owner(validation):
    published(validation, [(C2, "change-a", "app"), (C2, "change-b", "web")])
    cl.apply_validation_findings(validation.team, C2, [{"name": "web", "result": "fail"}], "t")
    finding(validation, "web", "web fails in validation at C 2222222222", "2222222222")


@pytest.mark.parametrize("rows, failed, results, runs, c10, what, bisect", [
    (
        [(P, "change-p", "app"), (C2, "change-a", "app"), (C2, "change-b", "web")],
        C2, {C2: [("fail", "web")]},
        ["2222222222222222222222222222222222222222"], "2222222222",
        "web fails in validation at C 2222222222; log: h:~/land-check-logs/2222222222222222222222222222222222222222.log"
        "; bisect undecided (2 squashes share C 2222222222): C 2222222222 publishes squashes "
        "change-a from zone/app, change-b from zone/web: sent to the zone that owns the failing code",
        {"from": "pppppppppppppppppppppppppppppppppppppppp", "to": "2222222222222222222222222222222222222222",
         "breaking": None, "reason": "2 squashes share C 2222222222"},
    ),
    (
        [(P, "change-p", "app"), (C1, "change-one", "app"), (C2, "change-x", "app"),
         (C2, "change-y", "web"), (C3, "change-three", "app")],
        C3, {C3: [("fail", "web")], C1: [("pass", "")], C2: [("fail", "web"), ("fail", "web")]},
        ["3333333333333333333333333333333333333333", "1111111111111111111111111111111111111111",
         "2222222222222222222222222222222222222222", "2222222222222222222222222222222222222222"], "3333333333",
        "web fails in validation at C 3333333333; log: h:~/land-check-logs/3333333333333333333333333333333333333333.log"
        "; bisect pppppppppp..3333333333 names 2222222222, which lands squashes "
        "change-x from zone/app, change-y from zone/web: sent to the zone that owns the failing code",
        {"from": "pppppppppppppppppppppppppppppppppppppppp", "to": "3333333333333333333333333333333333333333",
         "breaking": "2222222222222222222222222222222222222222", "reason": None},
    ),
], ids=["shared-failing-commit", "shared-breaking-commit"])
def test_validate_one_shared_legacy_batch(validation, rows, failed, results, runs, c10, what, bisect):
    published(validation, rows)
    passing(validation)
    validation.results.update(results)
    cl.validate_one(validation.team, TIER, failed)
    assert validation.commits == runs
    finding(validation, "web", what, c10, bisect)


@pytest.mark.parametrize("base_row, base_result, c1_result, runs, what_suffix, bisect", [
    (
        {"time": "earlier", "commit": P, "result": "pass", "seconds": 0,
         "tests": [], "skipped": True, "last_pass": "o" * 40},
        ("fail", "web"), [("fail", "web"), ("fail", "web")], [C3, P],
        "; fails at the bisect's base pppppppppp too, so no squash after it is blamed: sent to the zone that owns the failing code",
        {"from": P, "to": C3, "breaking": None, "reason": "fails at the base pppppppppp"},
    ),
    (
        {"time": "earlier", "commit": P, "result": "pass", "seconds": 1,
         "tests": [{"name": "web", "result": "load"}]},
        ("fail", "web"), [("fail", "web"), ("fail", "web")], [C3, P],
        "; fails at the bisect's base pppppppppp too, so no squash after it is blamed: sent to the zone that owns the failing code",
        {"from": P, "to": C3, "breaking": None, "reason": "fails at the base pppppppppp"},
    ),
    (
        {"time": "earlier", "commit": P, "result": "pass", "seconds": 0,
         "tests": [], "skipped": True, "last_pass": "o" * 40},
        ("pass", ""), [("pass", "")], [C3, P, C1, C2, C2],
        "; bisect pppppppppp..3333333333 names 2222222222, squash change-two from zone/web",
        {"from": P, "to": C3, "breaking": C2, "reason": None},
    ),
], ids=["skip-base-fails", "load-base-fails", "skip-base-passes"])
def test_non_clean_bisect_base(validation, base_row, base_result, c1_result, runs, what_suffix, bisect):
    published(validation, [(P, "change-p", "app"), (C1, "change-one", "app"),
                           (C2, "change-two", "web"), (C3, "change-three", "app")])
    (validation.team.dir / "validation-results.jsonl").write_text(json.dumps(base_row) + "\n")
    validation.results.update({C3: [("fail", "web")], P: [base_result], C1: c1_result,
                               C2: [("fail", "web"), ("fail", "web")]})
    cl.validate_one(validation.team, TIER, C3)
    assert validation.commits == runs
    items = cl.load_findings(validation.team, "validation")
    assert len(items) == 1
    item = items[0]
    assert (item["id"], item["test"], item["zone"], item["what"], item["bisect"]) == (
        "validation#1", "web", "web", fails("web", C3) + what_suffix, bisect)
    assert validation.team.notify.call_count == 1
    assert validation.team.notify.call_args.args[:2] == ("Coord-web", "REQUEST")


@pytest.mark.parametrize("probe, runs, zone, what_suffix, bisect", [
    ([("broken", ""), ("broken", "")], [C3, C1, C1], "app", "", None),
    ([("unproven", ""), ("unproven", "")], [C3, C1, C1], "app", "", None),
    ([("broken", ""), ("pass", "")], [C3, C1, C1, C2, C2], "web",
     "; bisect pppppppppp..3333333333 names 2222222222, squash change-two from zone/web",
     {"from": P, "to": C3, "breaking": C2, "reason": None}),
], ids=["broken-twice", "unproven-twice", "broken-then-pass"])
def test_unfinished_bisect_probe(validation, probe, runs, zone, what_suffix, bisect):
    setup_skipped(validation)
    validation.results[C1] = probe
    cl.validate_one(validation.team, TIER, C3)
    assert validation.commits == runs
    assert validation.logs[:3] == [None, None, C1 + "-rerun"]
    items = cl.load_findings(validation.team, "validation")
    assert len(items) == 1
    item = items[0]
    assert (item["id"], item["test"], item["zone"], item["what"]) == (
        "validation#1", "web", zone, fails("web", C3) + what_suffix)
    if bisect is None:
        assert "bisect" not in item
    else:
        assert item["bisect"] == bisect
    notes = [c for c in validation.team.notify.call_args_list if c.args[:2] == ("creator", "NOTE")]
    requests = [c for c in validation.team.notify.call_args_list if c.args[:2] == (f"Coord-{zone}", "REQUEST")]
    assert len(requests) == 1
    assert len(notes) == (1 if bisect is None else 0)
    assert validation.team.notify.call_count == len(requests) + len(notes)
    if notes:
        msg = notes[0].args[2]
        assert "1111111111" in msg
        assert "h:~/land-check-logs/" + C1 + ".log" in msg
        assert "h:~/land-check-logs/" + C1 + "-rerun.log" in msg


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
