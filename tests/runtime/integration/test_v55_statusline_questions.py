# codechi:test rit
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.parametrize("session, count, seed", [
    pytest.param("Director", 3, True, id="director"),
    pytest.param("orc", 0, True, id="orc"),
    pytest.param("Designer", 0, True, id="designer"),
    pytest.param("Backporter", 0, True, id="backporter"),
    pytest.param(None, None, True, id="missing-seat"),
    pytest.param("Unknown", None, True, id="unknown-asker"),
    pytest.param("Director", 0, False, id="missing-file"),
])
def test_statusline_questions(tmp_path: Path, session: str | None, count: int | None, seed: bool) -> None:
    team = tmp_path / "team"
    elsewhere = tmp_path / "elsewhere"
    team.mkdir()
    elsewhere.mkdir()
    manifest = tmp_path / "sample.toml"
    manifest.write_text(
        'product = "sample"\norc_agent = "repo-orchestrator"\n'
        '[[assistants]]\nname = "Director"\nagent = "director"\n'
        '[[assistants]]\nname = "Designer"\nagent = "designer"\n'
        '[[assistants]]\nname = "Backporter"\nagent = "backporter"\n'
    )
    if seed:
        (team / "questions.md").write_bytes(
            b"- q1 | 2026-12-01 Director | Direct?\n"
            b"- q2 | 2026-12-01 orc | Proxy? | Origin: Director\n"
            b"- q3 | 2026-12-01 Director | Fallback? | Origin: Outsider\n"
            b"- q4 | 2026-12-01 Unknown | Unknown?\n"
            b"- \xff stray\n"
        )
    (elsewhere / "questions.md").write_text("- q9 | 2026-12-01 Director | Wrong?\n")
    env = os.environ | {"CLAUDE_PROJECT_DIR": str(elsewhere), "HOME": str(elsewhere),
                        "CLAUDE_METRICS_DIR": str(tmp_path / "metrics"), "CODETEAM_MANIFEST": str(manifest)}
    env.pop("CODETEAM_SESSION", None)
    if session is not None:
        env["CODETEAM_SESSION"] = session
    output = subprocess.run(
        ["/bin/bash", str(ROOT / "bin/codeteam-statusline"), str(team)],
        input='{"effort": {"level": "medium"}}', text=True, capture_output=True, check=True,
        cwd=elsewhere, env=env,
    ).stdout
    assert output.startswith("[?] 0k tok  $0.00  ")
    assert output.endswith(f"Effort: medium  Questions: {count}\n" if count is not None else "Effort: medium\n")
    assert "not in question form" not in output
    if count is None:
        assert "Questions:" not in output
