# codechi:test rit
from functools import partial
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.model.handoff import Handoff
from dan.program.session import runtime_ports
from dan.runtime.init.carry_handoffs import carry_handoffs

from recovery_helpers.cold_start_case import cold_start_case


@pytest.mark.parametrize("canonical", [False, True], ids=["carry-original", "preserve-canonical"])
def test_rit_runtime_carry_team_memory_preserves_sources(
    cold_start_case: SimpleNamespace, tmp_path: Path, canonical: bool,
) -> None:
    case = cold_start_case.first
    source = tmp_path / "legacy" / "Backporter" / "ledger" / "reports" / "handoff.md"
    source.parent.mkdir(parents=True)
    original = b"Backporter legacy: preserve the release freeze and pending question.\n"
    source.write_bytes(original)
    modified_at = source.stat().st_mtime_ns
    current = "Backporter canonical: publication already recorded; next inspect the candidate.\n"
    if canonical:
        case.team.memory.write_handoff(Handoff("Backporter", "2026-12-29T12:00:00Z", current))
    carried: list[str] = []
    warnings: list[str] = []
    readable = partial(runtime_ports().handoff_readable, case.team.manifest)

    carry_handoffs(
        case.ports.files, case.open_memory, {"Backporter": source}, "2026-12-29T13:00:00Z",
        carried.append, warnings.append, readable,
    )

    saved = case.open_memory().handoff("Backporter")
    assert saved is not None
    assert saved.text == (current if canonical else original.decode())
    assert len(carried) == (0 if canonical else 1)
    assert warnings == []
    carried.clear()

    carry_handoffs(
        case.ports.files, case.open_memory, {"Backporter": source}, "2026-12-29T14:00:00Z",
        carried.append, warnings.append, readable,
    )

    assert case.open_memory().handoff("Backporter") == saved
    assert carried == []
    assert warnings == []
    assert source.read_bytes() == original
    assert source.stat().st_mtime_ns == modified_at
