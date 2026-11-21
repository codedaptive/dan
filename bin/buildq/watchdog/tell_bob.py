import subprocess

from buildq.repo_root import ROOT
from buildq.watchdog.constants import TEAMS


def tell_bob(text):
    """One line to Bob on codeteam's General: kept in its log and shown as a herdr notice, costing no session a turn
    (codeteam2 say to the user)."""
    subprocess.run([str(ROOT / "v2" / "bin" / "codeteam2"), "say", str(TEAMS / "codeteam.toml"), "general",
                    "Orc-Codeteam", "NOTE", "Bob", text], capture_output=True, text=True, timeout=60)
