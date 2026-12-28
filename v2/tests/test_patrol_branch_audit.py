# codechi:test rit
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import pytest
from dan.model.patrol import BranchLeftovers
from dan.patrol import findings as patrol

R = "https://user:token@host/x?access_token=y"


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        pytest.param(RuntimeError("git ls-remote https://u:tok@host/x.git refs/backup/*: denied"),
                     "branch audit skipped (RuntimeError: git ls-remote https://host/x.git refs/backup/*: denied)",
                     id="raise"),
        pytest.param(RuntimeError("git ls-remote " + R + " refs/backup/*: denied"),
                     "branch audit skipped (RuntimeError: git ls-remote https://host/x refs/backup/*: denied)",
                     id="raise-query"),
        pytest.param(RuntimeError("git ls-remote https://mirror:backup/x.git refs/backup/*: denied: "
                                  "deploy:s3cr3t@host:x.git"),
                     "branch audit skipped (RuntimeError: git ls-remote https:// refs/backup/*: "
                     "denied: deploy@host:x.git)",
                     id="later-part-scrubbed-first-url-userinfo-dropped"),
        pytest.param(None, None, id="clean"),
    ],
)
def test_findings_branch_audit(patrol_inputs, error, expected):
    t = SimpleNamespace(root=Path("/team"), lab=False, m={})
    team = SimpleNamespace(t=t, dir=Path("/team/v2"), manifest="fake.toml",
                           team_json=lambda: {"lanes": {"z": {}}}, held=lambda lane: False,
                           halted=lambda: False)
    store = SimpleNamespace(pending=lambda held=True: [])
    ports = patrol_inputs("/team/land/wo")
    with mock.patch.object(ports.ledger, "branch_leftovers", side_effect=error, return_value=BranchLeftovers([], [], [])):
        flags = patrol.findings(ports, team, {}, {}, store, 1_000_000.0)

    assert all(secret not in line for line in flags for secret in ("user:", "token", "access_token"))
    if expected:
        assert expected in flags
    else:
        assert not any(line.startswith("BRANCHES") or "branch audit skipped" in line for line in flags)


@pytest.mark.parametrize("manifest, local, remote, unmirrored, held, save_push, expected", [
    pytest.param({}, ["l1", "l2"], ["r1", "r2", "r3"], ["u1", "u2"], [], False, [
        "BRANCHES: 2 here and 3 on origin outside the rule, 2 not mirrored "
        "(codeteam branch-audit lists them): l1, l2, r1, r2, r3, u1",
    ], id="outside-order-limit"),
    pytest.param({}, [], [
        "refs/backup/lane/a", "refs/backup/lane/b", "refs/backup/lane/c", "refs/backup/lane/d",
        "refs/backup/lane/e", "refs/backup/lane/f", "refs/backup/lane/g", "integration",
    ], [], [], False, [
        "BRANCHES (legacy lane mirrors): 7 refs/backup/lane/* copies from before v5.5, "
        "kept apart from outside the rule: refs/backup/lane/a, refs/backup/lane/b, refs/backup/lane/c, "
        "refs/backup/lane/d, refs/backup/lane/e, refs/backup/lane/f",
    ], id="legacy-and-integration-limit"),
    pytest.param({"lane_branch_prefix": "crew/", "integration": "int2"}, ["l1", "int2"], [
        "refs/backup/crew/x", "refs/backup/lane/y", "refs/backup/int2", "r1",
    ], [], [], False, [
        "BRANCHES: 1 here and 1 on origin outside the rule, 0 not mirrored "
        "(codeteam branch-audit lists them): l1, r1",
        "BRANCHES: 1 on the backup mirror outside the rule (codeteam branch-audit lists them): refs/backup/lane/y",
        "BRANCHES (legacy lane mirrors): 1 refs/backup/crew/* copies from before v5.5, "
        "kept apart from outside the rule: refs/backup/crew/x",
    ], id="custom-prefix-and-integration"),
    pytest.param({"heads_remote": "gh", "mirror_remote": "omega"}, [], ["r1", "refs/backup/wo/x"], [], [], False, [
        "BRANCHES: 0 here and 1 on gh outside the rule, 0 not mirrored (codeteam branch-audit lists them): r1",
        "BRANCHES: 1 on omega outside the rule (codeteam branch-audit lists them): refs/backup/wo/x",
    ], id="named-remotes"),
    pytest.param({}, [], ["refs/backup/wo/a"], [], [], False, [
        "BRANCHES: 1 on the backup mirror outside the rule (codeteam branch-audit lists them): refs/backup/wo/a",
    ], id="backup-only-default"),
    pytest.param({}, [], [], ["integration"], [], False, [
        "BRANCHES: 0 here and 0 on origin outside the rule, 1 not mirrored "
        "(codeteam branch-audit lists them): integration",
    ], id="unmirrored-integration"),
    pytest.param({}, ["integration"], ["integration", "refs/backup/integration"], [], [], False, [],
                 id="integration-local-remote-only"),
    pytest.param({"land": {"integration": "int3"}}, ["int3", "l1"], [], [], [], False, [
        "BRANCHES: 1 here and 0 on origin outside the rule, 0 not mirrored "
        "(codeteam branch-audit lists them): l1",
    ], id="land-integration-name"),
    pytest.param({"heads_remote": "https://u:tok@host/r.git", "mirror_remote": "https://u:tok@mirror/b.git"},
                 [], ["r1", "refs/backup/wo/x"], [], [], False, [
        "BRANCHES: 0 here and 1 on https://host/r.git outside the rule, 0 not mirrored "
        "(codeteam branch-audit lists them): r1",
        "BRANCHES: 1 on https://mirror/b.git outside the rule (codeteam branch-audit lists them): refs/backup/wo/x",
    ], id="heads-remote-credentials"),
    pytest.param({"heads_remote": R, "mirror_remote": R}, [], ["r1", "refs/backup/wo/x"], [], [], False, [
        "BRANCHES: 0 here and 1 on https://host/x outside the rule, 0 not mirrored "
        "(codeteam branch-audit lists them): r1",
        "BRANCHES: 1 on https://host/x outside the rule (codeteam branch-audit lists them): refs/backup/wo/x",
    ], id="remote-query-credentials"),
    pytest.param({"heads_remote": "none"}, ["l1"], ["r1", "refs/backup/wo/x"], [], [], False, [
        "BRANCHES: 1 here outside the rule, 0 not mirrored (codeteam branch-audit lists them): l1",
        "BRANCHES: 1 on the backup mirror outside the rule (codeteam branch-audit lists them): refs/backup/wo/x",
    ], id="heads-remote-none"),
    pytest.param({}, ["l1"], ["r1"], [], [], False, [
        "BRANCHES: 1 here and 1 on origin outside the rule, 0 not mirrored "
        "(codeteam branch-audit lists them): l1, r1",
    ], id="heads-line-no-backup-refs"),
    pytest.param({"local_only": True, "heads_remote": "gh"}, ["l1"], ["r1"], [], [], False, [
        "BRANCHES: 1 here outside the rule, 0 not mirrored (codeteam branch-audit lists them): l1",
    ], id="local-only-heads-set"),
    pytest.param({}, ["l1"], ["refs/backup/wo/a"], [], ["refs/backup/wo/x"], True, [
        "BRANCHES: 1 here and 0 on origin outside the rule, 0 not mirrored "
        "(codeteam branch-audit lists them): l1",
        "HELD ON PURPOSE (branches): 1 finished work-order backups kept as recovery copies: refs/backup/wo/x",
    ], id="mirror-off-save-push"),
    pytest.param({"local_only": True}, ["l1"], ["refs/backup/wo/a"], [], [], False, [
        "BRANCHES: 1 here outside the rule, 0 not mirrored (codeteam branch-audit lists them): l1",
    ], id="mirror-off-local-only"),
    pytest.param({"mirror_remote": "omega"}, ["l1"], [], [], ["refs/backup/wo/x"], False, [
        "BRANCHES: 1 here and 0 on origin outside the rule, 0 not mirrored "
        "(codeteam branch-audit lists them): l1",
        "HELD ON PURPOSE (branches): 1 finished work-order backups on omega kept as recovery copies: refs/backup/wo/x",
    ], id="mirror-on-held-named"),
    pytest.param({}, ["l1"], [], [], ["refs/backup/wo/x"], False, [
        "BRANCHES: 1 here and 0 on origin outside the rule, 0 not mirrored "
        "(codeteam branch-audit lists them): l1",
        "HELD ON PURPOSE (branches): 1 finished work-order backups on the backup mirror kept as recovery copies: "
        "refs/backup/wo/x",
    ], id="held-backup-refs"),
    pytest.param({}, ["l1"], [], [], [], False, [
        "BRANCHES: 1 here and 0 on origin outside the rule, 0 not mirrored "
        "(codeteam branch-audit lists them): l1",
    ], id="no-held-backup-refs"),
])
def test_branch_groups_keep_order_and_limit(patrol_inputs, manifest, local, remote, unmirrored, held, save_push, expected):
    ports = patrol_inputs("/team")
    ports.ledger.local.extend(local)
    ports.ledger.remote.extend(remote)
    ports.ledger.unmirrored.extend(unmirrored)
    ports.ledger.held_branches.extend(held)
    team = SimpleNamespace(t=SimpleNamespace(root=Path("/team"), m=manifest), dir=Path("/team/v2"),
                           manifest="fake.toml", team_json=lambda: {"lanes": {}}, save_push=save_push)
    lines = patrol.findings(ports, team, {}, {}, SimpleNamespace(pending=lambda held: []))
    assert lines == expected
