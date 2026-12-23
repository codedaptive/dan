# codechi:test rit
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.parametrize("contents, expected", [
    (b"- q1 | 2026-12-01 Bob | x\xff\n- \xff stray\n", "Questions: 1 (+1 not in question form)\n"),
    (b"- q1 | 2026-12-01 Bob | Ok?\n", "Questions: 1\n"),
    (None, "$0.00\n"),
])
def test_statusline_questions(tmp_path: Path, contents: bytes | None, expected: str) -> None:
    team = tmp_path / "team"
    elsewhere = tmp_path / "elsewhere"
    team.mkdir()
    elsewhere.mkdir()
    (elsewhere / "questions.md").write_bytes(b"- q9 | 2026-12-01 Bob | Wrong?\n- not here\n- nor here\n")
    if contents is not None:
        (team / "questions.md").write_bytes(contents)
    assert subprocess.run(
        ["/bin/bash", str(ROOT / "bin/codeteam-statusline"), str(team)],
        input="{}", text=True, capture_output=True, check=True,
        cwd=elsewhere, env=os.environ | {"CLAUDE_PROJECT_DIR": str(elsewhere), "HOME": str(elsewhere)},
    ).stdout.endswith(expected)
