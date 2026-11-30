from pathlib import Path
import subprocess

import pytest


@pytest.mark.parametrize(
    "tree,given,expected",
    [
        ("wo/buildq/order-1", "1", "0"),
        ("wo/buildq/order-1", None, "0"),
        ("zwt/buildq", "1", "1"),
        ("zwt/buildq", "0", "0"),
        ("jj-integration", "1", "1"),
        ("jj-integration", "0", "0"),
    ],
)
def test_slot_cargo_incremental(tmp_path, tree, given, expected):
    stub = tmp_path / "stub"
    stub.mkdir()
    cargo = stub / "cargo"
    cargo.write_text('#!/bin/sh\nprintf "%s\\n" "${CARGO_INCREMENTAL-unset}" > "$RECORD"\n')
    cargo.chmod(0o755)
    env = {
        "PATH": f"{stub}:/usr/bin:/bin",
        "HOME": str(tmp_path),
        "GIT_CEILING_DIRECTORIES": str(tmp_path),
        "CODETEAM_QUEUE_DIR": str(tmp_path / "run" / "queue"),
        "CODETEAM_BUILDQ_TICKET": "t1",
        "RECORD": str(tmp_path / "record"),
    }
    if given is not None:
        env["CARGO_INCREMENTAL"] = given
    team = tmp_path / "team-x"
    for name in ("wo/buildq/order-1", "zwt/buildq", "jj-integration"):
        folder = team / name
        folder.mkdir(parents=True)
        subprocess.run(["git", "init", "-q"], cwd=folder, env=env, check=True)
    result = subprocess.run(
        [str(Path(__file__).resolve().parents[4] / "codeteam-slot"), "cargo", "build"],
        cwd=team / tree, env=env, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "record").read_text().strip() == expected
