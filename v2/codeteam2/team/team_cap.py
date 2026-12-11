"""Team.cap, bound in the class body in team/team.py."""
import os


@property
def cap(self):
    """Lanes awake at once: `[v2] cap`, else v1's own setting (team/max-awake-lanes, read each time so
    it can change while the loop runs, then the manifest's max_awake_lanes), else 16. moot's v1 cap
    is 40 in that file (found moving moot to v2, 2026-10-27)."""
    if "cap" in self.cfg:
        return int(self.cfg["cap"])
    f = self.t.home / "max-awake-lanes"
    if f.exists():
        try:
            return int(f.read_text().split()[0])
        except (ValueError, IndexError):
            pass
    if self.t.m.get("max_awake_lanes"):
        return int(self.t.m["max_awake_lanes"])
    return int(os.environ.get("CT_LANE_CAP", 16))
