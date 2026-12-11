#!/opt/homebrew/bin/python3 -u
"""rit_command exports the selector to every part of a compound command under a real shell."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_rit_command import rit_command

W = Path(tempfile.mkdtemp(prefix="rit-selector-export-"))
COMPOUND = 'true && echo "first=${CODETEAM_RIT_SELECTOR-unset}" && sh -c \'echo "child=${CODETEAM_RIT_SELECTOR-unset}"\''
ENV = {k: v for k, v in os.environ.items() if k != "CODETEAM_RIT_SELECTOR"}


def output(command):
    return subprocess.run(command, shell=True, cwd=W, env=ENV, capture_output=True, text=True, check=True).stdout


def test_compound_rit_test_exports_the_selector_to_every_part():
    assert output(rit_command("unused", "rit_", COMPOUND)) == "first=rit_\nchild=rit_\n"


failed = 0
for name, test in list(globals().items()):
    if name.startswith("test_") and callable(test):
        try:
            test()
            print(f"PASS {name}")
        except Exception as exc:
            failed += 1
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
for leftover in sorted(W.iterdir()):
    leftover.unlink()
W.rmdir()
print(f"{failed} failed" if failed else "all passed")
sys.exit(bool(failed))
