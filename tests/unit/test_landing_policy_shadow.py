import json

import pytest

import dan.landing.moves.review as review
import dan.landing.moves.save as moves_save
from dan.fakes.promotion import FakePolicy
from dan.landing.approval.storage import save_withdrawal
from dan.landing.landing.merge import land_under_zit_lock
from dan.landing.moves.review import keep_moved_approval
from dan.landing.publication.gate import publish
from dan.model.errors import JjError, PublishRefused
from dan.model.history import ZoneMove
from dan.model.process import Result
from dan.promotion.policy import policy
from dan.testing.wujiflow import approved_landing, history_store, joined_request
from dan.wujiflow.api import Workflow
from landing_cases import case


REASONS = {"missing": ["approval"], "failed": ["check"], "held": ["hold"], "stale": ["old"],
           "alternatives": [[{"name": "approval"}]]}
SEED = {"id": "prior", "name": "approval", "outcome": "pass", "revision": "old", "scope": "a"}


def _shadow(ports, team, transition, parent, revision, scope, results, eligible):
    answer = {"eligible": eligible, "requirements": [{"requirement": "approval", "alternatives": [{"name": "approval"}]}],
              "missing": ["approval"], "failed": ["check"], "held": ["hold"], "stale": ["old"]}
    fixture = {"name": "shadow", "policy": policy("integration", "main"), "results": results,
               "request": [{"operation": "evaluate", "transition": transition, "parent": parent,
                            "revision": revision, "scope": scope}], "expected": [{"answer": answer}]}
    ports.promotion = FakePolicy([] if eligible is None else [fixture])


def _check_shadow(ports, team, site, transition, revision, scope, today, eligible, agreed, fault="no-fixture"):
    path = team.root / "results" / "policy-shadow.jsonl"
    rows = [json.loads(line) for line in ports.files.read_text(path).splitlines()] if ports.files.exists(path) else []
    for row in rows:
        assert isinstance(row.pop("at"), str)
    expected = []
    if eligible is None or (today is not None and eligible != today):
        if fault == "bad-results" and rows:
            rows[0].get("reasons", {}).pop("detail", None)
        reasons = {"fault": fault} if fault == "bad-results" else (
            {"fault": "no-fixture", "detail": ""} if eligible is None else REASONS)
        expected.append({"transition": transition, "revision": revision, "scope": scope, "today": today,
                         "evaluate": eligible, "reasons": reasons})
    expected.append({"kind": "run", "site": site, "transition": transition, "revision": revision,
                     "scope": scope, "agreed": agreed})
    assert rows == expected


def _history(ports, team, tree):
    git = ports.git_history
    git.init(str(team.repo))
    wuji = history_store(git, team.repo, tree, remote=False)
    wuji.initialize(team.repo, "main", "integration", {"a": ["a"]})
    git.set_config(team.repo, "codeteam.publishPush", "false")
    joined_request(wuji, team.repo, path="a/file", text="changed\n")
    made = wuji.squash(team.repo, "a")
    ports.history = Workflow(git, git, wuji, ports.files, ports.clock, ports.proc, lambda: "", lambda: (1, ""), team.root, {})
    return git, wuji, made


@pytest.mark.parametrize("today,eligible,bad_results,agreed", [
    pytest.param(True, True, False, True, id="approved-agree"),
    pytest.param(True, False, False, False, id="approved-disagree"),
    pytest.param(True, None, False, None, id="approved-fault"),
    pytest.param(False, False, False, True, id="unapproved-agree"),
    pytest.param(False, True, False, False, id="unapproved-disagree"),
    pytest.param(False, None, False, None, id="unapproved-fault"),
    pytest.param(True, None, True, None, id="approved-bad-results"),
])
def test_land_under_zit_lock_shadow(case, today, eligible, bad_results, agreed):
    ports, team = case
    git, wuji, made = _history(ports, team, {"a/file": "base\n", "layout.toml": "top = [\n"})
    revision, change = made["commit"], made["change_id"]
    if today:
        ports.files.ensure_folder(team.dir / "approvals")
        team.save_record(team.dir / "approvals" / f"{revision}.json", {"zone": "a", "commit_id": revision})
    ports.files.ensure_folder(team.root / "results")
    if bad_results:
        ports.files.ensure_folder(team.root / "results/a.jsonl")
    else:
        ports.files.write_text(team.root / "results/a.jsonl", json.dumps(SEED) + "\n")
    _shadow(ports, team, "land", "integration", revision, "a", [SEED], eligible)
    with pytest.raises(SystemExit) as stopped:
        land_under_zit_lock(ports, team, change, change, "a")
    assert stopped.value.code == (2 if today else 5)
    assert git.resolve(team.repo, "refs/heads/integration") == wuji.origin
    _check_shadow(ports, team, "land", "land", revision, "a", today, eligible, agreed,
                  "bad-results" if bad_results else "no-fixture")


@pytest.mark.parametrize("today,eligible,agreed", [
    pytest.param(True, True, True, id="published-agree"),
    pytest.param(True, False, False, id="published-disagree"),
    pytest.param(True, None, None, id="published-fault"),
    pytest.param(False, False, True, id="missing-evidence-agree"),
    pytest.param(False, True, False, id="missing-evidence-disagree"),
    pytest.param(False, None, None, id="missing-evidence-fault"),
    pytest.param(None, True, None, id="refused-no-comparison"),
    pytest.param(None, None, None, id="refused-fault"),
    pytest.param("unapproved", True, None, id="unapproved-no-row"),
])
def test_publish_shadow(case, today, eligible, agreed):
    ports, team = case
    team.m["land"]["jin"] = 0
    git, wuji, made = _history(ports, team, {"a/file": "base\n"})
    tip = approved_landing(wuji, team.repo, made["commit"])
    base = git.resolve(team.repo, "main")
    if today is False:
        wuji.evidence.pop(tip)
    ports.proc.programs["git"] = lambda call: (0, Result(0, (tip + "\n").encode()))
    _shadow(ports, team, "publish", "main", tip, "integration", [], eligible)
    rec = {"change_id": made["change_id"], "zone": "a", "commit": made["commit"]}
    if today == "unapproved":
        save_withdrawal(ports, team, rec)
        assert publish(ports, team, rec, team.repo, base, recheck=True, passed=False,
                       comments=False, no_new_failure=False) == ([rec], None, None)
        assert git.resolve(team.repo, "main") == base
        assert not ports.files.exists(team.root / "results" / "policy-shadow.jsonl")
        return
    if today:
        assert publish(ports, team, rec, team.repo, base, recheck=True, passed=False,
                       comments=False, no_new_failure=False) == ([], None, tip)
        assert git.resolve(team.repo, "main") == tip
    elif today is False:
        with pytest.raises(JjError) as stopped:
            publish(ports, team, rec, team.repo, base, recheck=True, passed=False,
                    comments=False, no_new_failure=False)
        assert stopped.value.answer["outcome"] == "evidence-missing"
        assert git.resolve(team.repo, "main") == base
    else:
        left, refusal, target = publish(ports, team, rec, team.repo, tip, recheck=True, passed=False,
                                        comments=False, no_new_failure=False)
        assert left == [] and target is None
        assert isinstance(refusal, PublishRefused)
        assert (refusal.base, refusal.expected, refusal.position) == ("main", tip, base)
        assert git.resolve(team.repo, "main") == base
    _check_shadow(ports, team, "publish", "publish", tip, "integration", today, eligible, agreed)


@pytest.mark.parametrize("eligible,rerecorded,agreed", [
    pytest.param(False, None, True, id="asked-agree"),
    pytest.param(True, None, False, id="asked-disagree"),
    pytest.param(None, None, None, id="asked-fault"),
    pytest.param(True, True, True, id="rerecorded-agree"),
    pytest.param(False, True, False, id="rerecorded-disagree"),
    pytest.param(None, True, None, id="rerecorded-fault"),
    pytest.param(True, False, False, id="dropped-disagree"),
])
def test_keep_moved_approval_shadow(landing_case, monkeypatch, eligible, rerecorded, agreed):
    ports, team = landing_case
    ports.files.ensure_folder(team.root / "results")
    ports.files.write_text(team.root / "results/a.jsonl", json.dumps(SEED) + "\n")
    _shadow(ports, team, "land", "integration", "tip", "a", [SEED], eligible)
    calls = []
    if rerecorded is not None:
        monkeypatch.setattr(review, "kept_approval", lambda *args: ("re-record", "A"))
        def rerecord(ports, team, zone, approved, save):
            calls.append((zone, approved))
            return rerecorded
        monkeypatch.setattr(moves_save, "rerecord_if_approved", rerecord)
    assert keep_moved_approval(ports, team, "zone/a", ZoneMove("moved", {}, "changed", "tip", None),
                               "main", "A", "old" if rerecorded is not None else None) is None
    if rerecorded is None:
        assert len(team.notifications) == 1
        assert team.notifications[0][0:2] == ("Kong", "REQUEST")
        assert "A of zone/a" in team.notifications[0][2]
    else:
        assert calls == [("a", "old")]
        assert team.notifications == []
    _check_shadow(ports, team, "moved-approval", "land", "tip", "a",
                  rerecorded if rerecorded is not None else False, eligible, agreed)
