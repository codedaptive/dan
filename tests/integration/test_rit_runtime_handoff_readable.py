# codechi:test rit
import json
from pathlib import Path

import pytest

from dan.program.session import runtime_ports


def test_rit_local_runtime_handoff_readable_shared_verb_access_refuses_denied_handoff(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    home = tmp_path / "home"
    machine = home / ".codeteam" / "machine.toml"
    machine.parent.mkdir(parents=True)
    catalog = tmp_path / "catalog"
    policy = catalog / "products" / "handoff-rit" / "memory-access.toml"
    policy.parent.mkdir(parents=True)
    policy.write_text(
        '[memory-access.spec-guard]\nrepo = "read-write"\ncentral = "none"\nhandoff = "none"\n',
    )
    machine.write_text(f'[memory.policy]\ncatalog = {json.dumps(str(catalog))}\n')
    manifest = tmp_path / "team.toml"
    manifest.write_text(
        'product = "handoff-rit"\n[[assistants]]\nname = "reviewer"\nagent = "spec-guard"\n',
    )
    monkeypatch.setenv("HOME", str(home))
    ports = runtime_ports()

    refusal = ports.handoff_readable(manifest, "reviewer")

    assert refusal == (
        "reviewer (spec-guard) cannot use read for handoff in repo: "
        f"[memory-access.spec-guard] in {policy} grants none"
    )
