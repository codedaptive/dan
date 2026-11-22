#!/opt/homebrew/bin/python3 -u
"""Unit contracts for v5.2 removals. A ZUT script (rule 11): each check is an argparse refusal with Team
faked, or Team on a manifest in a temp folder that sets TMPDIR, and codeteam-land's import-time launchctl call is
faked. The team environment's test flags are tests/unit/land-removal-units-unit.py's test_team_environment_flags."""
import contextlib
import importlib
import io
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl")

W = Path(tempfile.mkdtemp(prefix="land-v52-removed-"))
(W / "repo").mkdir()
(W / "team.toml").write_text(f'repo = "{W / "repo"}"\nworktree_root = "{W / "root"}"\n'
                             f'[env]\nTMPDIR = "{W}"\n')
team = cl.Team(str(W / "team.toml"))
failed = 0


def t(label, cond, detail):
    global failed
    print(f"  {'PASS' if cond else 'FAIL'} {label}" + (f" {detail}" if not cond else ""))
    failed += not cond


def refused(label, args):
    result = "returned normally"
    try:
        with patch.object(cl, "Team", side_effect=RuntimeError("manifest read")), contextlib.redirect_stderr(io.StringIO()):
            cl.main([str(W / "team.toml"), *args])
    except SystemExit as exc:
        result = exc.code
    except RuntimeError as exc:
        result = str(exc)
    t(label, result == 2, f"expected argparse exit 2 before manifest, got {result!r}")


refused("verdict refused", ["verdict", "wo1", "land"])
refused("fixes-base refused", ["fixes-base", "wo1"])
refused("base-clear refused", ["base-clear"])
refused("land-one --skip-review refused", ["land-one", "wo1", "--skip-review"])
refused("promote --accept refused", ["promote", "abc", "--accept", "reason"])

t("Team landing defaults to landing", team.landing == "landing", repr(getattr(team, "landing", None)))

print(f"{failed} failed" if failed else "all passed")
sys.exit(1 if failed else 0)
