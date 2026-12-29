import pytest

from dan.landing.features.feature_unit import feature_unit
from dan.landing.features.producers_first import producers_first
from dan.landing.features.producers_stand import producers_stand
from dan.landing.features.revision_key import revision_key


@pytest.mark.parametrize(
    "features,change,expected",
    [
        pytest.param(
            {
                "first": {"parent_ready": True, "children": [
                    {"id": "a", "state": "closed", "change_id": "one"},
                    {"id": "b", "state": "closed", "change_id": "shared"},
                ]},
                "second": {"parent_ready": True, "children": [
                    {"id": "c", "state": "closed", "change_id": "shared"},
                    {"id": "d", "state": "closed", "change_id": "three"},
                ]},
                "third": {"parent_ready": True, "children": [
                    {"id": "e", "state": "closed", "change_id": "three"},
                    {"id": "f", "state": "closed", "change_id": "four"},
                ]},
            },
            "one", (["first", "second", "third"], {"one", "shared", "three", "four"}, 0),
            id="transitively-linked-features",
        ),
        pytest.param(
            {"feature": {"parent_ready": False, "children": [
                {"id": "a", "state": "joined", "change_id": "one"},
                {"id": "b", "state": "closed", "change_id": "two",
                 "dependencies": ["a"], "unmet_dependencies": ["a"]},
            ]}},
            "two", (["feature"], {"one", "two"}, 1),
            id="unmet-producer-holds-feature",
        ),
        pytest.param(
            {"feature": {"parent_ready": True, "children": [
                {"id": "a", "state": "closed", "change_id": "one"},
                {"id": "b", "state": "withdrawn", "change_id": "two"},
            ]}},
            "one", (["feature"], {"one"}, 0),
            id="withdrawn-child-excluded",
        ),
        pytest.param(
            {"feature": {"parent_ready": False, "children": [
                {"id": "a", "state": "withdrawn", "change_id": "one"},
                {"id": "b", "state": "closed", "change_id": "two",
                 "dependencies": ["a"], "unmet_dependencies": ["a"]},
            ]}},
            "two", (["feature"], {"two"}, 1),
            id="withdrawn-producer-does-not-satisfy-consumer",
        ),
        pytest.param(
            {"feature": {"parent_ready": False, "current": {"old": "new"}, "children": [
                {"id": "old", "state": "closed", "change_id": "old-change"},
                {"id": "new", "state": "joined", "attempt_of": "old", "group": "producer"},
                {"id": "consumer", "state": "closed", "change_id": "consumer-change",
                 "dependencies": ["old"], "unmet_dependencies": ["old"]},
            ]}},
            "consumer-change", (["feature"], {"consumer-change"}, 2),
            id="newest-attempt-without-squash-holds-feature",
        ),
    ],
)
def test_feature_unit(features, change, expected):
    parents, changes, waits = feature_unit(features, change)
    assert (parents, changes, len(waits)) == expected


@pytest.mark.parametrize(
    "features,approvals,expected",
    [
        pytest.param(
            {"feature": {"children": [
                {"id": "a", "change_id": "one", "dependencies": []},
                {"id": "b", "change_id": "two", "dependencies": ["a"]},
                {"id": "d", "change_id": "three", "dependencies": ["b"]},
            ]}},
            ["three", "two", "one"], ["one", "two", "three"],
            id="reverse-approval-chain",
        ),
        pytest.param(
            {"feature": {"children": [
                {"id": "a", "change_id": "one", "dependencies": []},
                {"id": "b", "change_id": "two", "dependencies": ["a"]},
                {"id": "c", "change_id": "independent", "dependencies": []},
            ]}},
            ["two", "independent", "one"], ["independent", "one", "two"],
            id="independent-approval-retains-place",
        ),
    ],
)
def test_producers_first(features, approvals, expected):
    assert producers_first(features, approvals) == expected


@pytest.mark.parametrize(
    "revisions,expected",
    [
        pytest.param({}, "", id="no-producers"),
        pytest.param({"b": "222", "a": "111"}, "a=111,b=222", id="sorted-producers"),
        pytest.param({"a": "111", "b": "333"}, "a=111,b=333", id="changed-producer"),
    ],
)
def test_revision_key(revisions, expected):
    assert revision_key(revisions) == expected


@pytest.mark.parametrize(
    "ran,revisions,expected",
    [
        pytest.param("", {}, True, id="no-producers"),
        pytest.param("a=111,b=222", {"b": "222", "a": "111"}, True, id="same-producers"),
        pytest.param("a=111", {"a": "111", "b": "222"}, False, id="producer-added"),
        pytest.param("a=111,b=222", {"a": "111"}, False, id="producer-removed"),
    ],
)
def test_producers_stand(ran, revisions, expected):
    assert producers_stand(None, None, "consumer", ran, revisions) is expected
