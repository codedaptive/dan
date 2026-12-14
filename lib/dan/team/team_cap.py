"""Team.cap, bound in the class body in team/team.py."""


@property
def cap(self):
    """Lanes awake at once: `[v2] cap`, else v1's own setting (team/max-awake-lanes, read each time so
    it can change while the loop runs, then the manifest's max_awake_lanes), else 16. moot's v1 cap
    is 40 in that file (found moving moot to v2, 2026-10-27)."""
    if "cap" in self.cfg:
        return int(self.cfg["cap"])
    f = self.home / "max-awake-lanes"
    if self.ports.files.exists(f):
        try:
            return int(self.ports.files.read_text(f).split()[0])
        except (ValueError, IndexError):
            pass
    if self.data.manifest.get("max_awake_lanes"):
        return int(self.data.manifest["max_awake_lanes"])
    return int(self.settings.lane_cap)
