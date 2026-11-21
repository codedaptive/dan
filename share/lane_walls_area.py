"""lane_walls_area: lane_walls' _area, a lane's own area from its team.json entry, which Walls and refused_by share.

lane_walls loads this file by path and binds _area on itself; the other pieces read it as host._area, never by import.
"""


def _area(entry):
    """A lane's own area from its team.json entry: its zone folder (not "" or ".") and its `owns`."""
    path = str(entry.get("path", "")).strip("/")
    return ([path] if path not in ("", ".") else []) + [str(o).strip("/") for o in entry.get("owns", []) or []]
