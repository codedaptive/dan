"""Points the disk scanner at the teams of the last snapshot."""
from pathlib import Path


def _follow_teams(scanner, snap):
    """Point the disk scanner at the teams the last snapshot listed (their roots, and each one's v2/deck cache
    folder), and make sure its thread runs."""
    teams = [t for t in snap.get("teams") or [] if t.get("root") and t.get("home")]
    scanner.roots = {t["name"]: t["root"] for t in teams}
    scanner.cache_dir_for = {t["name"]: Path(t["home"]) / "v2" / "deck" for t in teams}.get
    scanner.start()
