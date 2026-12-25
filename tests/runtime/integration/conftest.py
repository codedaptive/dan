import os
import sys
from pathlib import Path

import pytest


@pytest.fixture
def setup_question(tmp_path: Path, session: str, manifest_extra: str, backend: str,
                   questions: str) -> tuple[list[str], dict[str, str]]:
    root = Path(__file__).resolve().parents[3]
    manifest = tmp_path / "sample.toml"
    manifest.write_text(
        f'product = "sample"\nworktree_root = "{tmp_path}"\norc_agent = "repo-orchestrator"\n'
        + manifest_extra + '\n[[assistants]]\nname = "reader"\nagent = "security-reviewer"\n'
    )
    machine = tmp_path / ".codeteam/machine.toml"
    machine.parent.mkdir()
    machine.write_text(f'[memory.policy]\ncatalog = "{tmp_path}/catalog"\n')
    policy = tmp_path / "catalog/products/sample/memory-access.toml"
    policy.parent.mkdir(parents=True)
    policy.write_text('[memory-access.repo-orchestrator]\nrepo = "read-write"\n\n'
                      '[memory-access.security-reviewer]\nrepo = "read"\n')
    if backend:
        ledger = tmp_path / "team/ledger"
        ledger.mkdir(parents=True)
        (ledger / "memory-backend").write_text(backend)
    if questions:
        team = tmp_path / "team"
        team.mkdir(exist_ok=True)
        (team / "questions.md").write_text(questions)
    env = os.environ | {
        "CODETEAM_SESSION": session,
        "CODETEAM_TEAM": "sample",
        "HOME": str(tmp_path),
        "PYTHONPATH": os.pathsep.join((str(root / "lib"), os.environ.get("PYTHONPATH", ""))),
    }
    return [sys.executable, str(root / "bin/codeteam-question"), str(manifest)], env
