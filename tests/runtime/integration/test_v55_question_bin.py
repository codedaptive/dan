# codechi:test rit
import os
import subprocess
import sys
from pathlib import Path


def test_question_bin_closed_id_cannot_be_reused(tmp_path):
    root = Path(__file__).resolve().parents[3]
    manifest = tmp_path / "sample.toml"
    manifest.write_text(f'product = "sample"\nworktree_root = "{tmp_path}"\n')
    env = os.environ | {
        "CODETEAM_SESSION": "codeteam",
        "PYTHONPATH": os.pathsep.join((str(root / "lib"), os.environ.get("PYTHONPATH", ""))),
    }
    command = [sys.executable, str(root / "bin/codeteam-question"), str(manifest)]
    asked = subprocess.run(command + ["ask", "--id", "q1", "--problem", "We keep x."],
                           env=env, capture_output=True, text=True)
    assert asked.returncode == 0, asked.stderr
    answered = subprocess.run(command + ["answered", "q1", "fine"], env=env, capture_output=True, text=True)
    assert answered.returncode == 0, answered.stderr
    lines = (tmp_path / "team/questions-closed.md").read_text().splitlines()
    assert len(lines) == 1 and lines[0].startswith("- q1 | ") and lines[0].endswith(" answered by codeteam: fine")
    reused = subprocess.run(command + ["ask", "--id", "q1", "--problem", "Again."],
                            env=env, capture_output=True, text=True)
    assert reused.returncode == 2
    assert "q1 is already used" in reused.stderr
