# codechi:test zut
from functools import partial
from types import SimpleNamespace

import pytest

from dan.landing.approval.storage import save_approval
from dan.landing.land_files import HOLDS_FILE, SETS_FILE
from dan.landing.landing import membership, set_unapproved
from dan.model.process import Result


@pytest.mark.parametrize(
    "states,expected",
    [
        pytest.param({}, [], id="all-approved"),
        pytest.param({"web": "missing"}, ["web"], id="no-squash"),
        pytest.param({"core": "held"}, ["core"], id="held"),
        pytest.param({"app": "unapproved"}, ["app"], id="unapproved"),
        pytest.param({"web": "missing", "core": "held", "app": "unapproved"},
                     ["web", "core", "app"], id="set-order"),
    ],
)
def test_set_unapproved(landing_case, states, expected):
    ports, team = landing_case
    zones = ["web", "core", "app"]
    ports.history.squash_out = lambda repo, cwd, base, zone: (
        None if states.get(zone.removeprefix("zone/")) == "missing" else zone.removeprefix("zone/")
    )
    ports.history.resolve_revision = lambda repo, change: (change, f"{change}-commit")
    ports.files.ensure_folder(team.dir / "approvals")
    for zone in zones:
        if states.get(zone) != "unapproved":
            commit = f"{zone}-commit"
            team.save_record(team.dir / "approvals" / f"{commit}.json", {"zone": zone, "commit_id": commit})
    team.save_record(team.dir / HOLDS_FILE, {z: {} for z in zones if states.get(z) == "held"})
    assert set_unapproved.set_unapproved(ports, team, {"name": "pair", "zones": zones}) == expected


@pytest.mark.parametrize(
    "in_set,approved,crosses,expected",
    [
        pytest.param(True, ["app"], True,
                     "it waits for web, core in set pair: it lands together with them", id="waiting"),
        pytest.param(True, ["app", "web", "core"], False,
                     "its set pair is approved: it lands together with its set", id="complete"),
        pytest.param(False, [], True,
                     "it crosses zones: it may wait for a squash about to be approved", id="crosses"),
        pytest.param(False, [], False, "it crosses no zone: land it now", id="does-not-cross"),
    ],
)
def test_landing_when(landing_case, in_set, approved, crosses, expected):
    ports, team = landing_case
    zones = ["app", "web", "core"]
    team.zones = {"app": ["app"], "web": ["web"]}
    ports.history.squash_out = lambda repo, cwd, base, zone: zone.removeprefix("zone/")
    ports.history.resolve_revision = lambda repo, change: (change, f"{change}-commit")
    ports.history_git = lambda args, cwd: SimpleNamespace(
        stdout="base\nWuji-Squash-Of: source\n" if "-1" in args else "Request: work\n"
    )
    ports.files.ensure_folder(team.dir / "approvals")
    for zone in approved:
        commit = f"{zone}-commit"
        team.save_record(team.dir / "approvals" / f"{commit}.json", {"zone": zone, "commit_id": commit})
    if in_set:
        team.save_record(team.dir / SETS_FILE, {
            "pair": {"members": [{"zone": zone, "wo": "work"} for zone in zones]}
        })
    for zone in team.zones:
        ports.files.ensure_folder(team.repo / zone)
    ports.zone_tool = lambda: SimpleNamespace(scope_dirs=lambda root, path, depth: [path])
    ports.proc.programs["git"] = lambda call: (
        0,
        Result(0, (b"web/file.py\n" if "--name-only" in call.argv else b":000000 100644 a b A\0web/file.py\0")
               if crosses else b":100644 100644 a b M\0README.md\0"),
    )
    assert membership.landing_when(ports, team, "app", "C") == expected


@pytest.mark.parametrize(
    "approved,expected",
    [
        pytest.param(["app"], "it waits for web in set pair: it lands together with them", id="waiting"),
        pytest.param(["app", "web"], "its set pair is approved: it lands together with its set", id="complete"),
    ],
)
def test_carry_squash_approval(landing_case, approved, expected):
    ports, team = landing_case
    team.m = {"assistants": [{"name": "builder", "agent": "integration-builder"}]}
    ports.history.squash_out = lambda repo, cwd, base, zone: zone.removeprefix("zone/")
    ports.history.resolve_revision = lambda repo, change: (change, f"{change}-commit")
    ports.history_git = lambda args, cwd: SimpleNamespace(
        stdout="base\nWuji-Squash-Of: source\n" if "-1" in args else "Request: work\n"
    )
    ports.workflow = SimpleNamespace(unchanged_since=lambda repo, current, since: True)
    ports.save_approval = partial(save_approval, ports)
    ports.output = print
    ports.proc.programs["git"] = lambda call: (0, Result(0, b"app-commit 4102444800\n"))
    ports.files.ensure_folder(team.dir / "approvals")
    for zone in approved:
        commit = f"{zone}-commit"
        team.save_record(team.dir / "approvals" / f"{commit}.json", {
            "zone": zone, "commit_id": commit, "approved": "2000-01-01T00:00:00+00:00"
        })
    team.save_record(team.dir / SETS_FILE, {
        "pair": {"members": [{"zone": "app", "wo": "work"}, {"zone": "web", "wo": "work"}]}
    })
    made = SimpleNamespace(commit_id="app-commit", change_id="app")
    membership.carry_squash_approval(ports, team, "app", made, "app-commit")
    assert team.notifications == [("builder", "READY", f"approved app from zone/app at app-commit: {expected}")]
