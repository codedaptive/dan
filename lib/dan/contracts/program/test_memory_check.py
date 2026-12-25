"""Compose the memory check contract with the program implementation."""
from functools import partial
from pathlib import Path

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.program.verb_access import verb_access


@pytest.fixture(params=["verb_access", "fake"])
def memory_check(request):
    if request.param == "fake":
        from dan.fakes.memory_check_table import MemoryCheckTable

        return lambda seat: MemoryCheckTable(
            seat=seat,
            seats={"orc": "repo-orchestrator", "lead": "request-lead", "peer": "request-lead", "runner": "test-runner", "narrow": "repo-designer"},
            narrowing={"narrow": {"handoff": "own"}},
            access={
                "repo-orchestrator": {"repo": "read-write", "central": "read-write", "handoff": "team"},
                "repo-designer": {"repo": "read-write", "central": "read-write", "handoff": "team"},
                "request-lead": {"repo": "read-write", "central": "none", "handoff": "own"},
                "test-runner": {"repo": "none", "central": "none", "handoff": "none"},
                "test-writer": {"repo": "none", "central": "none", "handoff": "none"},
            },
            manifest="/scratch/team.toml",
        )
    files = FakeFiles("/scratch/catalog/products/sample", clock=FakeClock())
    machine = Path("/scratch/machine.toml")
    files.write_text(machine, '[memory.policy]\ncatalog = "/scratch/catalog"\n')
    files.write_text(Path("/scratch/catalog/products/sample/memory-access.toml"), """
[memory-access.repo-orchestrator]
repo = "read-write"
central = "read-write"
handoff = "team"
[memory-access.repo-designer]
repo = "read-write"
central = "read-write"
handoff = "team"
[memory-access.request-lead]
repo = "read-write"
central = "none"
handoff = "own"
[memory-access.test-runner]
repo = "none"
central = "none"
handoff = "none"
[memory-access.test-writer]
repo = "none"
central = "none"
handoff = "none"
""")
    manifest = {"product": "sample", "orc_agent": "repo-orchestrator", "assistants": [
        {"name": "lead", "agent": "request-lead"},
        {"name": "peer", "agent": "request-lead"},
        {"name": "runner", "agent": "test-runner"},
        {"name": "narrow", "agent": "repo-designer", "memory-access": {"handoff": "own"}},
    ]}
    return lambda seat: partial(verb_access, manifest, {"CODETEAM_SESSION": seat, "CODETEAM_TEAM": "sample"}, machine_toml=machine,
                                manifest_path=Path("/scratch/team.toml"), files=files)
