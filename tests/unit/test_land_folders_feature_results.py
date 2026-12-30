import pytest

from dan.fakes.team import RequestTeam
from dan.landing.folders.feature_inputs import feature_inputs
from dan.landing.folders.feature_results_stand import feature_results_stand
from dan.landing.folders.producer_zones import producer_zones
from dan.landing.folders.record_feature_results import record_feature_results
from dan.model.process import Result
from dan.testing.landing_folders import folder_case


@pytest.fixture
def child_case():
    ports = folder_case()
    team = RequestTeam(ports)
    team.zones = {"app": ["app"], "lib": ["lib"]}
    ports.features.cut("F")
    ports.features.cut("producer", parent="F", group="lib")
    ports.features.cut("sibling", parent="F", group="app")
    ports.features.cut("child", parent="F", group="app", depends_on=("producer", "sibling"))
    rec = {"wo": "child", "zone": "app", "parent": "F", "joined": "now", "joined_tip": "child-tip"}
    team.save_wo(rec)
    blobs = {"lib/file": "one", "docs/file": "one"}

    def git(call):
        if "rev-parse" in call.argv:
            return 0, Result(0, b"lib-tip\n")
        return 0, Result(0, "".join(f"100644 blob {blob}\t{path}\0" for path, blob in blobs.items()).encode())

    ports.proc.programs["git"] = git
    return ports, team, rec, blobs


def test_producer_zones_names_only_producers_in_other_zones(child_case):
    ports, _, rec, _ = child_case
    assert producer_zones(ports, rec) == {"producer": "lib"}
    assert producer_zones(ports, {"wo": "plain", "zone": "app"}) == {}


def test_dependency_added_after_the_cut_is_a_producer(child_case):
    ports, _, rec, _ = child_case
    ports.features.cut("late", parent="F", group="docs")
    ports.features.add_dependency("child", depends_on="late", at="2026-12-29T00:00:00+00:00", actor="test")
    assert producer_zones(ports, rec) == {"producer": "lib", "late": "docs"}


def test_producers_of_an_unrecorded_parent_exit_4(child_case):
    ports, _, rec, _ = child_case
    with pytest.raises(SystemExit) as refused:
        producer_zones(ports, {**rec, "parent": "missing"})
    assert refused.value.code == 4


def test_unjoined_child_has_no_side(child_case):
    ports, team, rec, _ = child_case
    team.save_wo({key: value for key, value in rec.items() if key != "joined"})
    assert feature_inputs(ports, team, "app") == ({}, [])


@pytest.mark.parametrize("changed,stands", [("docs/file", True), ("lib/file", False)])
def test_result_stands_until_a_producer_file_in_reach_changes(child_case, changed, stands):
    ports, team, _, blobs = child_case
    sides, keys = feature_inputs(ports, team, "app")
    assert sides == {"lib": "lib-tip"}
    assert not feature_results_stand(ports, team, "app")
    record_feature_results(ports, "app", keys)
    blobs[changed] = "two"
    assert feature_results_stand(ports, team, "app") is stands
