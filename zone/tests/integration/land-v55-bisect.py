"""Core validation joins actual land_v55 bisect and finding routing without moving the base."""
import importlib.machinery
import importlib.util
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

ROOT = Path(__file__).resolve().parents[3]
SEED = tempfile.TemporaryDirectory(prefix="land-v55-bisect-seed-", dir=ROOT)
SEED_REPO = Path(SEED.name) / "repo"
# No real jj operation is needed: the asserted interface is core validation to land_v55.
(SEED_REPO / ".jj").mkdir(parents=True)


def environment(home: Path) -> dict[str, str]:
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "HERDR_", "GIT_"))}
    env.update(HOME=str(home), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               CODETEAM_QUEUE_DIR=str(home.parent / "build-queue"))
    return env


loader = importlib.machinery.SourceFileLoader("cl_v55_bisect", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
sys.modules[loader.name] = cl
with patch.dict(os.environ, environment(Path(SEED.name) / "load-home"), clear=True):
    loader.exec_module(cl)
import codeteam_jj as jj

P = "p" * 40
C1 = "1" * 40
C2 = "2" * 40
C3 = "3" * 40
TIER = {"host": "h", "path": "p", "suite": "s"}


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
            monkeypatch.setattr(cl, "ssh", lambda *args, **kwargs: SimpleNamespace(returncode=1, stdout="", stderr=""))
            commits, results = [], {}

            def check(team, tier, commit, stage, disk):
                assert tier == TIER
                assert stage == "validation"
                assert disk is cl.disk_check
                commits.append(commit)
                result, names = results[commit].pop(0)
                return {"hash": commit, "result": result, "tail": f"FAILED ZONES: {names}",
                        "seconds": 1, "time": "t"}

            monkeypatch.setattr(cl, "check_at", check)
            yield SimpleNamespace(team=team, manifest=manifest, commits=commits, results=results,
                                  jj_calls=jj_calls, git=git)


def published(ctx, rows):
    (ctx.team.dir / "v55-published.jsonl").write_text("".join(
        json.dumps({"time": "t", "commit": commit, "change_id": change, "zone": zone}) + "\n"
        for commit, change, zone in rows))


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
    finding(validation, "web", "web fails in validation at C 2222222222", "2222222222")
    assert not (validation.team.dir / "v55-bisect.jsonl").exists()


def test_skipped_break_in_older_squash(validation, capsys):
    setup_skipped(validation)
    cl.validate_one(validation.team, TIER, C3)
    assert validation.commits == [C3, C1, C2, C2]
    assert capsys.readouterr() == ("bisect pppppppppp..3333333333: 1111111111 pass\n"
                                  "bisect pppppppppp..3333333333: 2222222222 fail\n"
                                  "bisect pppppppppp..3333333333: 2222222222 fail\n", "")
    finding(validation, "web", "web fails in validation at C 3333333333; bisect pppppppppp..3333333333 names 2222222222, squash change-two from zone/web",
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
        ("validation#1", "app", "app", "app fails in validation at C 3333333333; bisect undecided (2222222222 fails differently: web): sent to zone/app, which published C 3333333333", {"from": P, "to": C3, "breaking": None, "reason": "2222222222 fails differently: web"}),
        ("validation#2", "web", "app", "web fails in validation at C 3333333333; bisect undecided (2222222222 fails differently: web): sent to zone/app, which published C 3333333333", {"from": P, "to": C3, "breaking": None, "reason": "2222222222 fails differently: web"})]
    assert validation.team.notify.call_args_list == [
        call("Coord-app", "REQUEST", f"FIX-FORWARD validation#1 | zone app | test app | C 3333333333 | app fails in validation at C 3333333333; bisect undecided (2222222222 fails differently: web): sent to zone/app, which published C 3333333333. Route as a request for a lead; the fix goes up in the zone's next squash: codeteam-land {validation.manifest} squash app --fixes validation#1."),
        call("Coord-app", "REQUEST", f"FIX-FORWARD validation#2 | zone app | test web | C 3333333333 | web fails in validation at C 3333333333; bisect undecided (2222222222 fails differently: web): sent to zone/app, which published C 3333333333. Route as a request for a lead; the fix goes up in the zone's next squash: codeteam-land {validation.manifest} squash app --fixes validation#2.")]
    assert validation.jj_calls == []
    validation.git.assert_not_called()


def test_other_failure_counts_as_good(validation, capsys):
    setup_skipped(validation)
    validation.results[C2] = [("fail", "app")]
    cl.validate_one(validation.team, TIER, C3)
    assert validation.commits == [C3, C1, C2]
    assert capsys.readouterr() == ("bisect pppppppppp..3333333333: 1111111111 pass\n"
                                  "bisect pppppppppp..3333333333: 2222222222 fail\n", "")
    finding(validation, "app", "web fails in validation at C 3333333333; bisect pppppppppp..3333333333 names 3333333333, squash change-three from zone/app",
            "3333333333", {"from": P, "to": C3, "breaking": C3, "reason": None})
    rows = [json.loads(line) for line in (validation.team.dir / "v55-bisect.jsonl").read_text().splitlines()]
    assert [(row["commit"], row["result"], row["failing"]) for row in rows] == [
        (C1, "pass", []), (C2, "fail", ["app"])]


def test_open_old_failure_does_not_block(validation, capsys):
    setup_skipped(validation)
    cl.apply_validation_findings(validation.team, P, [{"name": "app", "result": "fail"}], "earlier")
    validation.team.notify.reset_mock()
    validation.results[C3] = [("fail", "app web")]
    validation.results[C2] = [("fail", "app web"), ("fail", "app web")]
    cl.validate_one(validation.team, TIER, C3)
    assert validation.commits == [C3, C1, C2, C2]
    assert capsys.readouterr() == ("bisect pppppppppp..3333333333: 1111111111 pass\n"
                                  "bisect pppppppppp..3333333333: 2222222222 fail\n"
                                  "bisect pppppppppp..3333333333: 2222222222 fail\n", "")
    items = cl.load_findings(validation.team, "validation")
    assert [(item["id"], item["test"], item["commits"]) for item in items] == [
        ("validation#1", "app", [P, C3]), ("validation#2", "web", [C3])]
    assert items[1]["zone"] == "web"
    assert items[1]["what"] == "web fails in validation at C 3333333333; bisect pppppppppp..3333333333 names 2222222222, squash change-two from zone/web"
    assert items[1]["bisect"] == {"from": P, "to": C3, "breaking": C2, "reason": None}
    validation.team.notify.assert_called_once_with(
        "Coord-web", "REQUEST", f"FIX-FORWARD validation#2 | zone web | test web | C 3333333333 | web fails in validation at C 3333333333; bisect pppppppppp..3333333333 names 2222222222, squash change-two from zone/web. Route as a request for a lead; the fix goes up in the zone's next squash: codeteam-land {validation.manifest} squash web --fixes validation#2.")
    rows = [json.loads(line) for line in (validation.team.dir / "v55-bisect.jsonl").read_text().splitlines()]
    assert [(row["commit"], row["result"], row["failing"]) for row in rows] == [
        (C1, "pass", []), (C2, "fail", ["app", "web"]), (C2, "fail", ["app", "web"])]
    assert validation.jj_calls == []
    validation.git.assert_not_called()


def test_open_old_failure_not_required_at_break(validation, capsys):
    setup_skipped(validation)
    cl.apply_validation_findings(validation.team, P, [{"name": "app", "result": "fail"}], "earlier")
    validation.team.notify.reset_mock()
    validation.results[C3] = [("fail", "app web")]
    validation.results[C2] = [("fail", "web"), ("fail", "web")]
    cl.validate_one(validation.team, TIER, C3)
    assert validation.commits == [C3, C1, C2, C2]
    assert capsys.readouterr() == ("bisect pppppppppp..3333333333: 1111111111 pass\n"
                                  "bisect pppppppppp..3333333333: 2222222222 fail\n"
                                  "bisect pppppppppp..3333333333: 2222222222 fail\n", "")
    items = cl.load_findings(validation.team, "validation")
    assert [(item["id"], item["test"], item["commits"]) for item in items] == [
        ("validation#1", "app", [P, C3]), ("validation#2", "web", [C3])]
    assert items[1]["zone"] == "web"
    assert items[1]["what"] == "web fails in validation at C 3333333333; bisect pppppppppp..3333333333 names 2222222222, squash change-two from zone/web"
    assert items[1]["bisect"] == {"from": P, "to": C3, "breaking": C2, "reason": None}
    validation.team.notify.assert_called_once_with(
        "Coord-web", "REQUEST", f"FIX-FORWARD validation#2 | zone web | test web | C 3333333333 | web fails in validation at C 3333333333; bisect pppppppppp..3333333333 names 2222222222, squash change-two from zone/web. Route as a request for a lead; the fix goes up in the zone's next squash: codeteam-land {validation.manifest} squash web --fixes validation#2.")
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
    finding(validation, "web", "web fails in validation at C 3333333333; bisect pppppppppp..3333333333 names 2222222222, squash change-two from zone/web",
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
    finding(validation, "app", "web fails in validation at C 3333333333; bisect undecided (2222222222 fails differently: app): sent to zone/app, which published C 3333333333",
            "3333333333", {"from": P, "to": C3, "breaking": None, "reason": "2222222222 fails differently: app"})


@pytest.mark.parametrize("names, shown", [("", "nothing named"), ("suite", "suite")])
def test_unnamed_or_suite_failure_is_undecided(validation, capsys, names, shown):
    setup_skipped(validation)
    validation.results[C1] = [("fail", names)]
    cl.validate_one(validation.team, TIER, C3)
    assert validation.commits == [C3, C1]
    assert capsys.readouterr() == ("bisect pppppppppp..3333333333: 1111111111 fail\n", "")
    reason = f"1111111111 fails differently: {shown}"
    finding(validation, "app", f"web fails in validation at C 3333333333; bisect undecided ({reason}): sent to zone/app, which published C 3333333333",
            "3333333333", {"from": P, "to": C3, "breaking": None, "reason": reason})


def test_confirm_pass_is_flaky(validation, capsys):
    setup_skipped(validation)
    validation.results[C2] = [("fail", "web"), ("pass", "")]
    cl.validate_one(validation.team, TIER, C3)
    assert validation.commits == [C3, C1, C2, C2]
    assert capsys.readouterr() == ("bisect pppppppppp..3333333333: 1111111111 pass\n"
                                  "bisect pppppppppp..3333333333: 2222222222 fail\n"
                                  "bisect pppppppppp..3333333333: 2222222222 pass\n", "")
    finding(validation, "app", "web fails in validation at C 3333333333; bisect undecided (2222222222 passed when run again: flaky): sent to zone/app, which published C 3333333333",
            "3333333333", {"from": P, "to": C3, "breaking": None, "reason": "2222222222 passed when run again: flaky"})


def test_step_error_is_undecided(validation, capsys):
    setup_skipped(validation)
    validation.results[C1] = [("error", "")]
    cl.validate_one(validation.team, TIER, C3)
    assert validation.commits == [C3, C1]
    assert capsys.readouterr() == ("bisect pppppppppp..3333333333: 1111111111 error\n", "")
    finding(validation, "app", "web fails in validation at C 3333333333; bisect undecided (1111111111 could not be validated: error): sent to zone/app, which published C 3333333333",
            "3333333333", {"from": P, "to": C3, "breaking": None, "reason": "1111111111 could not be validated: error"})


def test_no_pass_is_undecided(validation, capsys):
    published(validation, [(C1, "change-one", "web"), (C2, "change-two", "app")])
    validation.results[C2] = [("fail", "web")]
    cl.validate_one(validation.team, TIER, C2)
    assert validation.commits == [C2]
    assert capsys.readouterr() == ("", "")
    finding(validation, "app", "web fails in validation at C 2222222222; bisect undecided (no passing validation before C 2222222222): sent to zone/app, which published C 2222222222",
            "2222222222", {"from": None, "to": C2, "breaking": None, "reason": "no passing validation before C 2222222222"})


def test_pass_outside_published_log_searches_all_rows(validation, capsys):
    published(validation, [(C1, "change-one", "web"), (C2, "change-two", "app")])
    passing(validation)
    validation.results.update({C2: [("fail", "web")], C1: [("fail", "web"), ("fail", "web")]})
    cl.validate_one(validation.team, TIER, C2)
    assert validation.commits == [C2, C1, C1]
    assert capsys.readouterr() == ("bisect pppppppppp..2222222222: 1111111111 fail\n"
                                  "bisect pppppppppp..2222222222: 1111111111 fail\n", "")
    finding(validation, "web", "web fails in validation at C 2222222222; bisect pppppppppp..2222222222 names 1111111111, squash change-one from zone/web",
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
    finding(validation, "web", "web fails in validation at C 3333333333", "3333333333")
    assert not (validation.team.dir / "v55-bisect.jsonl").exists()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
