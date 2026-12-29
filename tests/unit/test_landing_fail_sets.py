# codechi:test zut
from functools import partial
from unittest.mock import Mock

import pytest

from dan.landing.checks import comparison
from dan.landing.folders import membership
from dan.landing.land_files import HOLDS_FILE, SETS_FILE
from dan.landing.landing import failure, unapproved
from landing_cases import base_red_case  # noqa: F401


@pytest.mark.parametrize("case", ["stamp", "sets-file", "head-partner", "transitive", "none-whole", "held"])
def test_fail_batch_keeps_partner_sets(base_red_case, monkeypatch, case):
    ports, team, original, folder = base_red_case
    zones = ["alpha", "bravo", "charlie", "delta", "echo", "foxtrot", "golf", "hotel"]
    ids = list("ABCDEFGH")
    members = [dict(change_id=change, zone=zone, commit=f"squash-{change}", position=original["position"])
               for change, zone in zip(ids, zones)]
    team.zones = {zone: [f"tests/{zone}"] for zone in zones}
    for member in members:
        team.save_record(team.dir / "approvals" / f"{member['commit']}.json",
                         {"commit_id": member["commit"], "zone": member["zone"]})
    rec = {"batch": members, "base": original["base"], "position": original["position"],
           "result_ids": original["result_ids"], "changed": []}
    ports.zone_set = partial(membership.zone_set, ports)
    pairs = [(0, 1), (2, 3), (4, 5), (6, 7)]
    if case in ("stamp", "transitive", "held", "none-whole"):
        for pair, (left, right) in enumerate(pairs):
            members[left]["v55_set"] = members[right]["v55_set"] = f"pair{pair}"
    if case == "transitive":
        del members[4]["v55_set"]
    if case == "held":
        team.save_record(team.dir / HOLDS_FILE, {"G": {"zone": "golf", "by": "Nagatha",
                         "at": "2026-12-22T06:00:00-06:00", "because": "awaiting review"}})
    if case in ("sets-file", "none-whole"):
        team.save_record(team.dir / SETS_FILE, {
            f"pair{n}": {"members": [{"zone": zones[i], "wo": f"wo-{ids[i]}"} for i in pair]}
            for n, pair in enumerate(pairs)
        })
    if case in ("head-partner", "transitive"):
        edges = [(1, 0), (3, 2)] if case == "head-partner" else [(4, 1), (5, 4)]
        git, repo = ports.git_history, str(team.repo)
        tree = git.write_tree(repo)
        for dependent, partner in edges:
            wo = f"wo-{ids[dependent]}"
            commit = git.commit_tree(repo, tree, (rec["base"],), f"joined\n\nRequest: {wo}")
            git.update_ref(repo, f"refs/heads/zone/{zones[dependent]}", commit)
            team.save_record(team.wo_file(wo), {"zone": zones[dependent], "joined": "now",
                                               "partners": [zones[partner]]})
    failing_indexes = [0, 2, 4, 6] if case == "none-whole" else [0, 2]
    failures = {i: f"tests/{zones[i]}/test_own.py:3 test_own_red" for i in failing_indexes}
    landings = []
    emitted, errors = [], []
    ports.emit = lambda text, **kwargs: (errors if kwargs.get("file") else emitted).append(text)
    ports.jin.tests_for = Mock(return_value=[])

    def land_batch(ports, team, changes, *, zones):
        landings.append(changes)
        return folder, {**rec, "batch": [member for member in members if member["change_id"] in changes]}

    monkeypatch.setattr(unapproved.landing_assemble, "land_batch", land_batch)
    reset = Mock(return_value=rec["base"])
    monkeypatch.setattr(failure.publication_reset, "reset_landing", reset)
    monkeypatch.setattr(unapproved.landing_waiting, "wait_for_verdict", Mock())
    failure.fail_batch(ports, team, rec, folder, list(failures.values()))
    reset.assert_called_once_with(ports, team, rec, folder)

    for i in failing_indexes:
        assert not ports.files.exists(team.dir / "approvals" / f"squash-{ids[i]}.json")
        requests = [text for to, kind, text in team.notifications if to == f"Coord-{zones[i]}" and kind == "REQUEST"]
        assert len(requests) == 1 and ids[i] in requests[0] and failures[i] in requests[0]

    returned = [] if case == "sets-file" else [(1, 0), (3, 2)]
    if case == "sets-file":
        for i in (1, 3):
            assert ports.files.exists(team.dir / "approvals" / f"squash-{ids[i]}.json")
            assert not any(to == f"Coord-{zones[i]}" for to, _, _ in team.notifications)
    if case == "transitive":
        returned.extend([(4, 1), (5, 4)])
    if case == "none-whole":
        returned.extend([(5, 4), (7, 6)])
    if case == "held":
        returned.append((7, 6))
        assert ports.files.exists(team.dir / "approvals" / "squash-G.json")
        assert "held G: awaiting review; not re-staged" in emitted
        assert not any(to == "Coord-golf" and kind == "REQUEST" for to, kind, _ in team.notifications)
    for i, partner in returned:
        keeps_approval = case != "head-partner" and not (case == "transitive" and i == 4)
        assert ports.files.exists(team.dir / "approvals" / f"squash-{ids[i]}.json") == keeps_approval
        requests = [text for to, kind, text in team.notifications if to == f"Coord-{zones[i]}" and kind == "REQUEST"]
        assert len(requests) == 1
        assert ids[i] in requests[0] and f"{zones[partner]} {ids[partner]}:" in requests[0]
        reason = "held" if case == "held" and partner == 6 else (
            "failed at G7" if partner in failing_indexes else "returned with its partner"
        )
        assert reason in requests[0]
        assert any(f"failed {ids[i]}:" in line and f"back to zone/{zones[i]}" in line for line in emitted)
    expected = {"sets-file": [["B", "D", "E", "F", "G", "H"]], "none-whole": [],
                "transitive": [["G", "H"]], "held": [["E", "F"]]}
    assert landings == expected.get(case, [["E", "F", "G", "H"]])


@pytest.mark.parametrize("case", ["held-out", "partner-request", "partner-approval", "partner-output", "all-skipped", "chain-skipped"])
def test_off_path_fail_keeps_held_out(base_red_case, monkeypatch, case):
    ports, team, original, folder = base_red_case
    skipped = case in ("all-skipped", "chain-skipped")
    zones = {"all-skipped": ["alpha", "bravo"], "chain-skipped": ["alpha", "bravo", "charlie"]}.get(
        case, ["alpha", "bravo", "charlie", "delta"])
    members = [dict(change_id=change, zone=zone, commit=f"squash-{change}", position=original["position"])
               for change, zone in zip("ABCD", zones)]
    team.zones = {zone: [f"tests/{zone}"] for zone in zones}
    for member in members:
        team.save_record(team.dir / "approvals" / f"{member['commit']}.json",
                         {"commit_id": member["commit"], "zone": member["zone"]})
    rec = {"batch": members, "base": original["base"], "position": original["position"],
           "result_ids": original["result_ids"], "changed": []}
    held_id, held_zone = ("A", "alpha") if skipped else ("C", "charlie")
    team.save_record(team.dir / HOLDS_FILE, {held_id: {"zone": held_zone, "by": "Nagatha",
                     "at": "2026-12-22T06:00:00-06:00", "because": "awaiting review"}})
    ports.zone_set = partial(membership.zone_set, ports)
    git, repo = ports.git_history, str(team.repo)
    commit = git.commit_tree(repo, git.write_tree(repo), (rec["base"],), "joined\n\nRequest: wo-B")
    git.update_ref(repo, "refs/heads/zone/bravo", commit)
    team.save_record(team.wo_file("wo-B"), {"zone": "bravo", "joined": "now", "partners": [held_zone]})
    if case == "chain-skipped":
        git.update_ref(repo, "refs/heads/zone/charlie",
                       git.commit_tree(repo, git.write_tree(repo), (rec["base"],), "joined\n\nRequest: wo-C"))
        team.save_record(team.wo_file("wo-C"), {"zone": "charlie", "joined": "now", "partners": ["bravo"]})
    ports.jin.tests_for = Mock(return_value=[])
    ports.jin.prove = Mock(return_value={
        "exit": 0, "inventory": 1, "answered": 0, "ran": 1, "remaining": 0,
        "tests": [{"test": "test_something_red", "outcome": "pass", "message": "",
                   "disputed": False, "answered": False, "result_id": "result"}],
        "refusal": None, "findings": [], "feedback": [],
    })
    landings, emitted, errors = [], [], []
    ports.emit = lambda text, **kwargs: (errors if kwargs.get("file") else emitted).append(text)

    def land_batch(ports, team, changes, *, zones):
        landings.append(changes)
        return folder, {**rec, "batch": [member for member in members if member["change_id"] in changes]}

    monkeypatch.setattr(comparison.landing_assemble, "land_batch", land_batch)
    monkeypatch.setattr(comparison.publication_reset, "reset_landing", Mock(return_value=rec["base"]))
    wait = Mock()
    monkeypatch.setattr(comparison.landing_waiting, "wait_for_verdict", wait)
    if skipped:
        runs = comparison._one_out(ports, team, rec, folder, "land-verdict", ["test_something_red"],
                                   [[member] for member in members])
        assert runs == [f"without {member['change_id']}: held A" for member in members]
        return

    failure.fail_batch(ports, team, rec, folder, ["test_something_red"])
    assert landings
    assert all("C" not in changes and "B" not in changes for changes in landings)
    assert ports.files.exists(team.dir / "approvals" / "squash-C.json")
    assert emitted.count("held C: awaiting review; not re-staged") == 1
    assert not any(to == "Coord-charlie" and kind == "REQUEST" for to, kind, _ in team.notifications)
    if case != "held-out":
        wait.assert_called_once()
    if case == "partner-request":
        requests = [text for to, kind, text in team.notifications if to == "Coord-bravo" and kind == "REQUEST"]
        assert len(requests) == 1
        assert "B comes back with its partner charlie C: held" in requests[0]
        assert "it lands again with its partners once they are fixed and squashed again" in requests[0]
    elif case == "partner-approval":
        assert not ports.files.exists(team.dir / "approvals" / "squash-B.json")
    elif case == "partner-output":
        assert emitted.count("returned B: with its partner C; back to zone/bravo") == 1
        assert not any(line.startswith("failed B:") for line in emitted)
