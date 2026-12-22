# codechi:test rit
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.parametrize("contents, expected", [
    (b"- q1 | 2026-12-01 Bob | x\xff\n- \xff stray\n", "Questions: 1 (+1 not in question form)\n"),
    (b"- q1 | 2026-12-01 Bob | Ok?\n", "Questions: 1\n"),
])
def test_statusline_questions(tmp_path: Path, contents: bytes, expected: str) -> None:
    questions = tmp_path / "questions.md"
    questions.write_bytes(contents)
    assert subprocess.run(
        ["/bin/bash", str(ROOT / "bin/codeteam-statusline"), str(questions)],
        input="{}", text=True, capture_output=True, check=True,
        cwd=tmp_path, env=os.environ | {"CLAUDE_PROJECT_DIR": str(tmp_path), "HOME": str(tmp_path)},
    ).stdout.endswith(expected)
