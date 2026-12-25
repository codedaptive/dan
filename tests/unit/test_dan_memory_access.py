# codechi:test zut
import pytest

from dan.fakes.memory_catalog import FakeMemoryCatalog
from dan.fakes.seat_roles import FakeSeatRoles
from dan.model.memory_access import memory_access
from dan.seat.seat_memory_access import seat_memory_access


CATALOG = {
    "repo-orchestrator": {"repo": "read-write", "central": "read-write", "handoff": "team"},
    "repo-designer": {"repo": "read-write", "central": "read-write", "handoff": "team"},
    "director": {"repo": "read-write", "central": "read-write", "handoff": "team"},
    "zone-coordinator": {"repo": "read-write", "central": "none", "handoff": "own"},
    "request-lead": {"repo": "read-write", "central": "none", "handoff": "own"},
    "spec-guard": {"repo": "read-write", "central": "none", "handoff": "own"},
    "integration-builder": {"repo": "read-write", "central": "none", "handoff": "own"},
    "docs": {"repo": "read-write", "central": "none", "handoff": "own"},
    "docs-review": {"repo": "read-write", "central": "none", "handoff": "own"},
    "security-reviewer": {"repo": "read", "central": "none", "handoff": "own", "handoff_session_only": True},
    "preflight-checker": {"repo": "none", "central": "none", "handoff": "none"},
    "test-writer": {"repo": "none", "central": "none", "handoff": "none"},
    "port-coder": {"repo": "none", "central": "none", "handoff": "none"},
    "mechanical-coder": {"repo": "none", "central": "none", "handoff": "none"},
    "test-runner": {"repo": "none", "central": "none", "handoff": "none"},
    "change-reviewer": {"repo": "none", "central": "none", "handoff": "none"},
    "spec-guard-check": {"repo": "none", "central": "none", "handoff": "none"},
    "root-cause-investigator": {"repo": "none", "central": "none", "handoff": "none"},
    "test-scout": {"repo": "none", "central": "none", "handoff": "none"},
    "test-mover": {"repo": "none", "central": "none", "handoff": "none"},
    "bakeoff-worker": {"repo": "none", "central": "none", "handoff": "none"},
}

EXPECTED = {
    "repo-orchestrator": ("write", "write", "write", "write", "write", "read", "none"),
    "repo-designer": ("write", "write", "write", "write", "write", "read", "none"),
    "director": ("write", "write", "write", "write", "write", "read", "none"),
    "zone-coordinator": ("write", "none", "write", "none", "write", "none", "none"),
    "request-lead": ("write", "none", "write", "none", "write", "none", "none"),
    "spec-guard": ("write", "none", "write", "none", "write", "none", "none"),
    "integration-builder": ("write", "none", "write", "none", "write", "none", "none"),
    "docs": ("write", "none", "write", "none", "write", "none", "none"),
    "docs-review": ("write", "none", "write", "none", "write", "none", "none"),
    "security-reviewer": ("read", "none", "read", "none", "write", "none", "none"),
    "preflight-checker": ("none", "none", "none", "none", "none", "none", "none"),
    "test-writer": ("none", "none", "none", "none", "none", "none", "none"),
    "port-coder": ("none", "none", "none", "none", "none", "none", "none"),
    "mechanical-coder": ("none", "none", "none", "none", "none", "none", "none"),
    "test-runner": ("none", "none", "none", "none", "none", "none", "none"),
    "change-reviewer": ("none", "none", "none", "none", "none", "none", "none"),
    "spec-guard-check": ("none", "none", "none", "none", "none", "none", "none"),
    "root-cause-investigator": ("none", "none", "none", "none", "none", "none", "none"),
    "test-scout": ("none", "none", "none", "none", "none", "none", "none"),
    "test-mover": ("none", "none", "none", "none", "none", "none", "none"),
    "bakeoff-worker": ("none", "none", "none", "none", "none", "none", "none"),
}

QUERIES = (
    ("decision", "repo", True), ("decision", "central", True),
    ("milestone_status", "repo", True), ("milestone_status", "central", True),
    ("handoff", "repo", True), ("handoff", "repo", False),
    ("handoff", "central", True),
)

TABLE_ROWS = [
    pytest.param(CATALOG, role, kind, scope, {"own": own, "session": True}, expected,
                 id=f"{role}-{kind}-{scope}-own-{own}")
    for role, levels in EXPECTED.items()
    for (kind, scope, own), expected in zip(QUERIES, levels)
]

RULE_ROWS = [
    pytest.param(CATALOG, "missing", "decision", "repo", {}, "none", id="missing-role"),
    pytest.param({"seat": {}}, "seat", "decision", "repo", {}, "none", id="missing-repo-field"),
    pytest.param({"seat": {}}, "seat", "handoff", "repo", {}, "none", id="missing-handoff-field"),
    pytest.param({"seat": {"repo": "invalid"}}, "seat", "decision", "repo", {}, "none", id="unknown-value"),
    pytest.param({"seat": {"handoff": "invalid"}}, "seat", "handoff", "repo", {}, "none", id="unknown-handoff"),
    pytest.param(CATALOG, "repo-orchestrator", "unknown", "repo", {}, "none", id="unknown-kind"),
    pytest.param(CATALOG, "repo-orchestrator", "decision", "unknown", {}, "none", id="unknown-scope"),
    pytest.param(CATALOG, "repo-orchestrator", "handoff", "unknown", {}, "none", id="unknown-handoff-scope"),
    pytest.param(CATALOG, "security-reviewer", "handoff", "repo", {"session": False}, "none", id="security-reviewer-not-session"),
    pytest.param(CATALOG, "security-reviewer", "handoff", "repo", {}, "none", id="security-reviewer-session-omitted"),
    pytest.param(CATALOG, "request-lead", "handoff", "repo", {}, "write", id="lead-session-omitted"),
    pytest.param(CATALOG, "repo-orchestrator", "decision", "repo", {"narrow": {"repo-orchestrator": {"repo": "read"}}}, "read", id="narrow-read"),
    pytest.param(CATALOG, "repo-orchestrator", "decision", "repo", {"narrow": {"repo-orchestrator": {"repo": "none"}}}, "none", id="narrow-none"),
    pytest.param(CATALOG, "security-reviewer", "decision", "repo", {"narrow": {"security-reviewer": {"repo": "read-write"}}}, "read", id="narrow-no-widen"),
    pytest.param(CATALOG, "repo-orchestrator", "decision", "repo", {"narrow": {"repo-orchestrator": {"repo": "invalid"}}}, "none", id="narrow-invalid"),
    pytest.param(CATALOG, "repo-orchestrator", "handoff", "repo", {"narrow": {"repo-orchestrator": {"handoff": "own"}}, "own": False}, "none", id="narrow-handoff"),
    pytest.param(CATALOG, "repo-orchestrator", "decision", "repo", {"narrow": {"docs": {"repo": "none"}}}, "write", id="narrow-unnamed-role"),
    pytest.param(CATALOG, "repo-orchestrator", "decision", "repo", {"narrow": {"repo-orchestrator": {"central": "none"}}}, "write", id="narrow-unnamed-field"),
    pytest.param(CATALOG, "repo-orchestrator", "decision", "central", {"parent": "zone-coordinator"}, "none", id="parent-central"),
    pytest.param(CATALOG, "repo-orchestrator", "handoff", "repo", {"parent": "zone-coordinator", "own": False}, "none", id="parent-handoff"),
    pytest.param(CATALOG, "repo-orchestrator", "decision", "repo", {"parent": "missing"}, "none", id="parent-missing"),
    pytest.param(CATALOG, "repo-orchestrator", "decision", "repo", {"parent": "test-writer"}, "none", id="parent-no-access"),
    pytest.param(CATALOG, "repo-orchestrator", "decision", "repo", {"parent": "zone-coordinator", "narrow": {"zone-coordinator": {"repo": "read"}}}, "read", id="parent-narrowed"),
]


@pytest.mark.parametrize("table,role,kind,scope,options,expected", TABLE_ROWS + RULE_ROWS)
def test_memory_access(table, role, kind, scope, options, expected):
    assert memory_access(table, role, kind, scope, **options) == expected


@pytest.mark.parametrize(
    "seat,kind,scope,options,expected",
    [
        pytest.param("kong", "decision", "repo", {}, "write", id="guard-repo"),
        pytest.param("kong", "decision", "repo", {"agent": "spec-guard-check"}, "none", id="check-repo"),
        pytest.param("kong", "decision", "central", {"agent": "spec-guard-check"}, "none", id="check-central"),
        pytest.param("kong", "handoff", "repo", {"agent": "spec-guard-check"}, "none", id="check-own"),
        pytest.param("kong", "handoff", "repo", {"agent": "spec-guard-check", "target": "orc"}, "none", id="check-other"),
        pytest.param("security", "handoff", "repo", {}, "write", id="security-session-own"),
        pytest.param("security", "handoff", "repo", {"target": "orc"}, "none", id="security-session-other"),
        pytest.param("lead", "handoff", "repo", {"agent": "security-reviewer"}, "none", id="security-subagent"),
        pytest.param("orc", "decision", "repo", {"agent": "port-coder"}, "none", id="port-coder-intersection"),
        pytest.param("lane", "decision", "central", {"agent": "repo-orchestrator"}, "none", id="seat-restricts-agent"),
        pytest.param("lane", "decision", "repo", {"agent": "request-lead"}, "write", id="shared-repo-write"),
        pytest.param("orc", "handoff", "repo", {"target": "lane"}, "read", id="team-handoff-other"),
        pytest.param("orc", "handoff", "repo", {}, "write", id="team-handoff-own"),
        pytest.param("orc", "handoff", "repo", {"target": "orc"}, "write", id="team-handoff-explicit-own"),
        pytest.param("orc", "handoff", "repo", {"target": "seat-of-team-b"}, "read", id="team-handoff-non-seat-left-to-verb-access"),
        pytest.param("lane", "handoff", "repo", {"target": "orc"}, "none", id="own-handoff-other"),
        pytest.param("narrowed", "decision", "repo", {}, "read", id="seat-narrowed"),
        pytest.param("narrowed", "decision", "repo", {"agent": "request-lead"}, "read", id="agent-seat-narrowed"),
        pytest.param("missing", "decision", "repo", {}, "none", id="unresolved-seat"),
        pytest.param(None, "decision", "repo", {}, "none", id="unset-session"),
        pytest.param("orc", "decision", "repo", {"agent": "unknown"}, "none", id="unknown-agent"),
    ],
)
def test_seat_memory_access(seat, kind, scope, options, expected):
    roles = FakeSeatRoles(
        {"kong": "spec-guard", "orc": "repo-orchestrator", "lane": "zone-coordinator",
         "lead": "request-lead", "security": "security-reviewer", "narrowed": "repo-orchestrator"},
        {"narrowed": {"repo": "read"}},
    )
    catalog = FakeMemoryCatalog(CATALOG)
    environ = {"CODETEAM_SESSION": seat} if seat is not None else {}
    assert seat_memory_access(roles, catalog, environ, kind, scope, **options) == expected


@pytest.mark.parametrize(
    "agent,expected",
    [
        pytest.param("port-coder-2", "read", id="port-coder-2"),
        pytest.param("mechanical-coder-3", "read", id="mechanical-coder-3"),
        pytest.param("port-coder-x", "none", id="port-coder-x"),
    ],
)
def test_seat_memory_access_numbered_coders(agent, expected):
    roles = FakeSeatRoles({"orc": "repo-orchestrator"})
    catalog = FakeMemoryCatalog({
        **CATALOG,
        "port-coder": {"repo": "read", "central": "none", "handoff": "none"},
        "mechanical-coder": {"repo": "read", "central": "none", "handoff": "none"},
    })
    assert seat_memory_access(roles, catalog, {"CODETEAM_SESSION": "orc"},
                              "decision", "repo", agent=agent) == expected
