import json
import os
import warnings
from pathlib import Path

import pytest

from dan.adapters.ccwko import Ccwko
from dan.fakes.promotion import FakePolicy
from dan.landing.cases.publish_web import publish_web
from dan.landing.cases.real_join_case import real_join_case
from dan.landing.folders.ting_index import forget_folder
from dan.landing.land_files import INTEGRATION_FOLDER
from dan.landing.landing.merge import land_under_zit_lock
from dan.landing.publication.gate import publish
from dan.landing.records.evidence import add_evidence, record_publish_evidence
from dan.landing.records.record_result import record_result

ORDERS, ACTOR = ("R", "S"), "codeteam-land"


class RecordedPromotion:
    def __init__(self, store, events, binary=None):
        self.store, self.events, self.binary, self.succeeded, self.received = store, events, binary, [], []

    def evaluate(self, *args, **kwargs):
        self.received.append(kwargs.pop("store", None))
        return (self.binary or FakePolicy(())).evaluate(*args, store=self.store, **kwargs)

    def record_result(self, order, result):
        entry = (order, result.name, result.outcome, result.revision, result.scope)
        self.events.append(entry)
        target = self.binary or FakePolicy([{"name": "shadow", "expected": [{}], "request": [
            {**result.to_json(), "operation": "result", "id": order, "result_id": result.id}]}])
        target.record_result(order, result, store=self.store)
        self.succeeded.append(entry)


def _promotion(case, events):
    binary = os.environ.get("CCWKO_FEATURE_BINARY")
    store = case.ports.promotion_store
    if not binary:
        return RecordedPromotion(store, events)
    assert Path(binary).is_absolute() and Path(binary).is_file(), "CCWKO_FEATURE_BINARY must name a file"
    real = Ccwko(case.ports.proc, case.ports.files, binary)
    for order in ORDERS:
        real.cut(order, store=store, group="app", goal="deliver", done_when="done",
                 at="2026-12-29T12:00:00Z", actor="tester")
    return RecordedPromotion(store, events, real)


def _observe_wuji(wuji, monkeypatch, events):
    add = wuji.add_evidence

    def observed(repo, name, commit):
        answer = add(repo, name, commit)
        events.append(("wuji", name, answer["record"]["commit"], answer["record"]["actor"]))
        return answer

    monkeypatch.setattr(wuji, "add_evidence", observed)


def _approved_squash(case, tmp_path):
    ports, team, wuji = case.ports, case.team, case.ports.history.wuji
    case.git(case.repo, "branch", "integration", case.old)
    assert wuji.join(case.tree)["outcome"] == "joined"
    second = tmp_path / "wo/app/rwt-S"
    wuji.request_folder(case.repo, "app", "rwt-S", second, ("app",))
    (second / "app/own.py").write_text("value = 20\n")
    wuji.save(second, ("app/own.py",), "second request")
    assert wuji.join(second)["outcome"] == "joined"
    made = wuji.squash(case.repo, "app", "app change")
    approval = team.dir / "approvals" / f"{made['commit']}.json"
    approval.parent.mkdir(parents=True, exist_ok=True)
    approval.write_text(json.dumps({"commit_id": made["commit"], "zone": "app"}))
    record_result(ports, team, "approval", "pass", made["commit"], "app", "kong", [str(approval)])
    return made["commit"], made["change_id"]


def _write_site(case, request, site, commit, squash, change):
    ports, team = case.ports, case.team
    rec = {"zone": "app", "change_id": change, "commit": squash, "g7_tested": commit, "result_ids": []}
    if site == "direct-approval":
        add_evidence(ports, team, "approval", squash)
    elif site == "merge":
        ports.files.write_text(team.dir / "ccwuji-setup.json", "{}")
        request.addfinalizer(lambda: forget_folder(ports, team.root / INTEGRATION_FOLDER))
        _, landed, landing = land_under_zit_lock(ports, team, change, change, "app")
        assert landing.landed and landed == squash, landing
    elif site == "direct-publish":
        record_publish_evidence(ports, team, rec, True, False)
    else:
        case.git(case.repo, "checkout", "--detach", "integration")
        assert publish(ports, team, rec, case.repo, case.old, recheck=False, passed=True,
                       comments=False, no_new_failure=False) == ([], None, commit)


@pytest.mark.parametrize("site,name,scope", [
    ("direct-approval", "approval", "app"), ("direct-publish", "g7-passed", "integration"),
    ("merge", "approval", "app"), ("publish", "g7-passed", "integration"),
    ("jin-publish", "ccjin-proven", "integration"),
], ids=["direct-approval", "direct-publish", "actual-merge", "non-jin-publish", "jin-publish"])
def test_land_ccwko_switch(tmp_path, monkeypatch, request, site, name, scope):
    case = real_join_case(tmp_path, monkeypatch, request.addfinalizer,
                          jin=2 if site == "jin-publish" else 0, indexed=False)
    wuji, events = case.ports.history.wuji, []
    case.ports.promotion = promotion = _promotion(case, events)
    warnings.warn(f"ccwko backend: {promotion.binary.binary if promotion.binary else 'shared FakePolicy'}")
    squash, change = _approved_squash(case, tmp_path)
    commit = squash
    if scope == "integration":
        wuji.add_evidence(case.repo, "approval", squash)
        commit = wuji.land(case.repo, squash)["integration"]
    _observe_wuji(wuji, monkeypatch, events)
    _write_site(case, request, site, commit, squash, change)
    attempts = [(order, name, "pass", commit, scope) for order in ORDERS]
    write = ("wuji", name, commit, ACTOR)
    assert events == ([*attempts, write] if site == "merge" else [write, *attempts])
    assert promotion.succeeded == attempts
    assert set(promotion.received) <= {promotion.store}
    assert promotion.received or site in ("direct-approval", "direct-publish")


@pytest.mark.parametrize("missing", [
    "publish_web.py:20 add_evidence approval", "publish_web.py:22 record_publish_evidence g7-passed",
], ids=["publish-web-approval-no-record", "publish-web-publish-no-record"])
def test_land_ccwko_switch_publish_web(tmp_path, monkeypatch, request, missing):
    case = real_join_case(tmp_path, monkeypatch, request.addfinalizer, neighbour=True, indexed=False)
    events = []
    _observe_wuji(case.ports.history.wuji, monkeypatch, events)
    warnings.warn("ccwko backend: shared FakePolicy installed by publish_web.py:10")
    published = publish_web(case)
    squash = json.loads(next((case.team.dir / "approvals").glob("*.json")).read_text())["commit_id"]
    assert events == [("wuji", "approval", squash, ACTOR), ("wuji", "g7-passed", published, ACTOR)]
    rows = map(json.loads, (case.team.root / "results/policy-shadow.jsonl").read_text().splitlines())
    faults = [(row["order"], row["name"], row["revision"], row["scope"], row["reasons"]["fault"])
              for row in rows if row.get("kind") == "record"]
    assert faults == [("validation-publish-web", "approval", squash, "web", "no-fixture"),
                      ("validation-publish-web", "g7-passed", published, "integration", "no-fixture")]
    pytest.xfail(f"no ccwko record for {missing}")
