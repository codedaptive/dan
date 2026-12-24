# codechi:test zut
import pytest

from dan.fakes.memory_catalog import FakeMemoryCatalog
from dan.manifest.manifest_seat_roles import ManifestSeatRoles
from dan.seat.seat_memory_access import seat_memory_access
from dan.model.team_memory_error import TeamMemoryError


POLICY = {
    "spec-guard": {"repo": "read-write", "central": "none", "handoff": "own"},
    "repo-orchestrator": {"repo": "read-write", "central": "read-write", "handoff": "team"},
    "repo-designer": {"repo": "read-write", "central": "read-write", "handoff": "team"},
    "zone-coordinator": {"repo": "read-write", "central": "none", "handoff": "own"},
}
MANIFEST = {
    "orc_agent": "repo-orchestrator",
    "lane_agent": "zone-coordinator",
    "assistants": [{"name": "Kong", "agent": "spec-guard"},
                   {"name": "Designer", "agent": "repo-designer"}],
    "lanes": [{"name": "shared"}, {"name": "design", "agent": "repo-designer"}],
}


@pytest.mark.parametrize(
    "manifest,seat,scope,expected",
    [
        pytest.param(MANIFEST, "Kong", "repo", "write", id="assistant"),
        pytest.param(MANIFEST, "orc", "central", "write", id="orchestrator"),
        pytest.param(MANIFEST, "shared", "repo", "write", id="lane-repo"),
        pytest.param(MANIFEST, "shared", "central", "none", id="lane-central"),
        pytest.param(MANIFEST, "design", "central", "write", id="lane-agent-override"),
        pytest.param({**MANIFEST, "seats": {"reviewer": "Kong"}}, "Kong", "repo", "write", id="alias-kong"),
        pytest.param({**MANIFEST, "seats": {"reviewer": "Guard"}}, "Kong", "repo", "write", id="alias-renamed"),
        pytest.param({**MANIFEST, "seats": {"reviewer": "Same", "designer": "Same"}},
                     "Kong", "central", "none", id="shared-alias-guard"),
        pytest.param({**MANIFEST, "seats": {"reviewer": "Same", "designer": "Same"}},
                     "Designer", "central", "write", id="shared-alias-designer"),
        pytest.param(MANIFEST, "Kong", "central", "none", id="no-alias-guard"),
        pytest.param(MANIFEST, "Designer", "central", "write", id="no-alias-designer"),
        pytest.param({"assistants": [{"name": "Kong", "agent": "spec-guard",
                                       "memory-access": {"repo": "read"}}]},
                     "Kong", "repo", "read", id="manifest-narrowing"),
        pytest.param({"assistants": [{"name": "Unknown", "agent": "not-in-policy"}]},
                     "Unknown", "repo", "none", id="missing-policy-role"),
    ],
)
def test_manifest_seat_roles(manifest, seat, scope, expected):
    catalog = FakeMemoryCatalog(POLICY)
    assert seat_memory_access(ManifestSeatRoles(manifest, POLICY), catalog,
                              {"CODETEAM_SESSION": seat}, "decision", scope) == expected


@pytest.mark.parametrize(
    "narrowing,message",
    [
        pytest.param({"central": "read-write"}, "Kong: memory-access central exceeds policy", id="above-policy"),
        pytest.param({"repo": "unknown"}, "Kong: invalid memory-access setting repo", id="unknown-value"),
        pytest.param({"unknown": "read"}, "Kong: invalid memory-access setting unknown", id="unknown-key"),
    ],
)
def test_manifest_seat_roles_refuses_invalid_narrowing(narrowing, message):
    manifest = {"assistants": [{"name": "Kong", "agent": "spec-guard", "memory-access": narrowing}]}
    with pytest.raises(TeamMemoryError) as raised:
        ManifestSeatRoles(manifest, POLICY)
    assert str(raised.value) == message
