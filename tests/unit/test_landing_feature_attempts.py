from copy import deepcopy

import pytest

from dan.fakes.promotion import FakePolicy
from dan.landing.features.record_landed import record_landed
from dan.landing.features.store import FeatureStore


@pytest.fixture
def attempts(landing_case):
    ports, team = landing_case
    children = [
        {"id": "old", "parent": "parent", "group": "producer", "state": "closed",
         "dependencies": [], "unmet_dependencies": [], "cleanup_pending": False,
         "squash": "old-commit", "change_id": "old-change"},
        {"id": "middle", "parent": "parent", "group": "producer", "state": "withdrawn",
         "attempt_of": "old", "dependencies": [], "unmet_dependencies": [], "cleanup_pending": False,
         "squash": "middle-commit", "change_id": "middle-change"},
        {"id": "new", "parent": "parent", "group": "producer", "state": "joined",
         "attempt_of": "middle", "dependencies": [], "unmet_dependencies": [], "cleanup_pending": False,
         "squash": "new-commit", "change_id": "new-change"},
        {"id": "consumer", "parent": "parent", "group": "consumer-zone", "state": "closed",
         "dependencies": ["old"], "unmet_dependencies": ["old"], "cleanup_pending": False,
         "squash": "consumer-commit", "change_id": "consumer-change"},
    ]
    answer = {"parent": "parent", "children": deepcopy(children), "parent_ready": False}
    ports.promotion = FakePolicy([{"name": "attempts", "request": [
        {"operation": "feature", "parent": "parent"}], "expected": [{"answer": answer}]}])
    team.save_record(team.dir / "v55-features.json", {"parent": answer})
    return ports, team, FeatureStore(ports, team), children


@pytest.mark.parametrize("new_state,waiting", [
    pytest.param("joined", True, id="newest-open"),
    pytest.param("closed", False, id="newest-closed"),
])
def test_attempt_dependency_readiness(attempts, new_state, waiting):
    ports, _, store, children = attempts
    policy_children = deepcopy(children)
    policy_children[2]["state"] = new_state
    policy_children[3]["unmet_dependencies"] = ["old"] if waiting else []
    ports.promotion = FakePolicy([{"name": "attempts", "request": [
        {"operation": "feature", "parent": "parent"}], "expected": [{"answer": {
            "parent": "parent", "children": policy_children, "parent_ready": not waiting}}]}])
    with store.edit() as features:
        features["parent"]["children"][2]["state"] = new_state
    feature = store.read()["parent"]
    consumer = next(child for child in feature["children"] if child["id"] == "consumer")
    assert bool(consumer["unmet_dependencies"]) is waiting
    assert feature["parent_ready"] is not waiting
    assert feature["children"][0] == children[0]
    assert feature["children"][1] == children[1]


@pytest.mark.parametrize("consumer,expected", [
    pytest.param("consumer", {"new": "new-commit"}, id="latest-attempt-side"),
])
def test_attempt_producer_sides(attempts, consumer, expected):
    _, _, store, _ = attempts
    assert store.sides(consumer) == expected


@pytest.mark.parametrize("consumer,expected", [
    pytest.param("consumer", ["producer/new"], id="latest-attempt-partner"),
])
def test_attempt_producer_partners(attempts, consumer, expected):
    _, _, store, _ = attempts
    assert store.partners(consumer) == expected


@pytest.mark.parametrize("change,prior_landed,parent_landed", [
    pytest.param("consumer-change", {}, False, id="newest-not-landed"),
    pytest.param("consumer-change", {"new": "already-published"}, True, id="all-current-landed"),
    pytest.param("new-change", {"consumer": "already-published"}, True, id="last-current-lands"),
])
def test_record_landed_current_attempts(attempts, change, prior_landed, parent_landed):
    ports, team, store, children = attempts
    with store.edit() as features:
        for child in features["parent"]["children"]:
            if child["id"] in prior_landed:
                child["landed"] = prior_landed[child["id"]]
    before = store.read()["parent"]["children"][:2]
    record_landed(ports, team, change, "published")
    feature = store.read()["parent"]
    assert feature["children"][:2] == before
    assert [child for child in feature["children"] if child.get("change_id") == change][0]["landed"] == "published"
    assert ("landed" in feature) is parent_landed
    if parent_landed:
        assert feature["landed"]["commit"] == "published"
