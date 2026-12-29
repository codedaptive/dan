# codechi:test zut
from pathlib import Path

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.program.handoff_readable import handoff_readable


@pytest.mark.parametrize("policy,seat,environ,tokens", [
    pytest.param(False, "seat", {"CODETEAM_TEAM": "sample"}, None, id="no-policy-readable"),
    pytest.param(True, "seat", {"CODETEAM_TEAM": "sample"}, None, id="policy-own-readable"),
    pytest.param(False, "", {"CODETEAM_TEAM": "sample"}, ("CODETEAM_SESSION is unset or empty",), id="empty-seat"),
    pytest.param(False, "unknown", {"CODETEAM_TEAM": "sample"},
                 ("unknown", "[[assistants]]", "/scratch/team.toml"), id="unknown-seat"),
    pytest.param(False, "seat", {"CODETEAM_TEAM": "other"},
                 ("CODETEAM_TEAM=other is not team sample of /scratch/team.toml",), id="other-team"),
    pytest.param(True, "design", {"CODETEAM_TEAM": "sample"}, ("grants none",), id="policy-none"),
    pytest.param(True, "seat", {"CODETEAM_TEAM": "sample", "CODETEAM_SESSION": "design"}, None,
                 id="seat-overrides-environ"),
])
def test_handoff_readable(policy, seat, environ, tokens):
    files = FakeFiles("/scratch/catalog/products/sample", clock=FakeClock())
    machine = Path("/scratch/machine.toml")
    manifest_path = Path("/scratch/team.toml")
    manifest = {
        "product": "sample",
        "assistants": [{"name": "seat", "agent": "spec-guard"}],
        "lanes": [{"name": "design", "agent": "docs"}],
    }
    if policy:
        files.write_text(machine, '[memory.policy]\ncatalog = "/scratch/catalog"\n')
        files.write_text(
            Path("/scratch/catalog/products/sample/memory-access.toml"),
            '[memory-access.spec-guard]\nrepo = "read-write"\ncentral = "none"\nhandoff = "own"\n'
            '[memory-access.docs]\nrepo = "none"\ncentral = "none"\nhandoff = "none"\n',
        )
    else:
        files.write_text(machine, '[memory.central]\nbackend = "moot"\n')
    result = handoff_readable(manifest, seat, environ=environ, machine_toml=machine,
                              manifest_path=manifest_path, files=files)
    if tokens is None:
        assert result is None
    else:
        assert isinstance(result, str) and result
        for token in tokens:
            assert token in result
