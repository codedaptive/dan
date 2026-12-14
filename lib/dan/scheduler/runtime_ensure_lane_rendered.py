"""Runtime.ensure_lane_rendered: a lane's roles rendered before its first start."""
from pathlib import Path

from dan.model.team import Session


def ensure_lane_rendered(self, s: Session) -> None:
    """A coordinator's launch cwd (s.cwd, the folder its launch script cd's into) made when its first message
    arrives has no .claude until the roles are rendered, and a session started there exits at once (codeteam-jj
    #3802/#3803, 2026-11-11). Render the roles first. A render error or refusal is logged and never stops the
    start."""
    render = getattr(self.team, "render_roles", None)
    if s.kind != "lane" or render is None:
        return
    try:
        if not self.files.is_dir(Path(s.cwd) / ".claude"):
            render()
            self.log(f"{s.display}: its launch cwd had no .claude; roles rendered before the start")
    except (Exception, SystemExit) as e:    # a render refuses with SystemExit; neither stops a start
        self.log(f"render roles for {s.display}: {type(e).__name__}: {e}")
