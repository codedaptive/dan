"""DISK: each team's size, its worktrees and their build parts, fitted to the room."""
import math

from ._bar import _bar
from ._box import _box
from ._c import _c
from ._column import _column
from ._dicts import _dicts
from ._dur import _dur
from ._ease import _ease
from ._fit import _fit
from ._free import _free
from ._gb import _gb
from ._halted import NAME_CAP
from ._mapping import _mapping
from ._num import _num
from ._tail import _tail
from ._wrap import _wrap

# Colour a worktree's row when its first four build-output parts (cargo-target, target, .build, node_modules) sum
# above 10 GiB, the figure of the model's build_out_alert_gb, whose alert sums only cargo-target, target and .build.
BUILD_RED_GB = 10
BUILD_PARTS = ("cargo-target", "target", ".build", "node_modules", ".codegraph", "scratchpad")
# A DISK worktree tail of 14 keeps its row's lead (`  <tail> 123.4G  `, 25 cells) to half the dock's 49-cell body,
# so the first build part (`node_modules 123.4G`, 19) still shares it; the rest wrap under it.
PATH_CAP = 14


def _worktree_rows(w, body):
    """Path tail and size, then every build part and its size, largest first, wrapping onto continuation rows."""
    parts = _mapping(w.get("parts"))
    colour = "salmon" if sum(_num(parts.get(p)) or 0 for p in BUILD_PARTS[:4]) > BUILD_RED_GB else "dim"
    present = sorted((p for p in BUILD_PARTS if p in parts), key=lambda p: -(_num(parts[p]) or 0))
    return _wrap(_c(f"  {_tail(w.get('path'), PATH_CAP)} {_gb(w.get('size_gb'))}  ", colour),
                 [_c(f"{p} {_gb(parts[p])}", colour) for p in present], body, "  ")


def _disk_groups(teams, width, motion):
    measured = sorted([t for t in teams if isinstance(t.get("disk"), dict)],
                      key=lambda t: -(_num(t["disk"].get("size_gb")) or 0))
    order = measured + [t for t in teams if not isinstance(t.get("disk"), dict)]
    top = max((_num(t["disk"].get("size_gb")) or 0 for t in measured), default=1) or 1
    groups = []
    for t in order:
        disk = t.get("disk")
        name = _column(_c(t.get("name") or "?", "bold"), NAME_CAP + 1)
        if not isinstance(disk, dict):
            groups.append((_fit([(name, 0), (_c("not measured yet", "dim"), 0)], width - 4), []))
            continue
        row = _fit([(name, 0), (_bar(disk.get("size_gb"), top, 12, "blue", _ease(motion, f"disk:{t.get('name')}")), 0),
                    (_c(f" {_gb(disk.get('size_gb')):>7}"), 0)], width - 4)
        groups.append((row, [_worktree_rows(w, width - 4) for w in _dicts(disk.get("worktrees"))[:5]]))
    return groups


def _disk_rows(groups, largest, room):
    # Keep every team. Try fewer whole worktrees per team before sacrificing any largest rows.
    for k in range(5, 0, -1):
        rows = sum(([name] + sum(worktrees[:k], []) for name, worktrees in groups), [])
        if len(rows) + len(largest) + 2 <= room:
            return rows + largest
        if k == 1 and len(rows) + 2 <= room:
            return rows + largest[:room - len(rows) - 2]
    rows = [name for name, _ in groups]
    return rows if len(rows) + 2 <= room else None


def _disk(teams, snap, now, width, room=math.inf, motion=False):
    largest = [_c(f"largest {_gb(x.get('size_gb'))} {x.get('part') or '?'} {_tail(x.get('path'), PATH_CAP)}", "dim")
               for x in _dicts(_mapping(snap.get("builds")).get("largest"))]
    if not teams and not largest:
        return []
    rows = _disk_rows(_disk_groups(teams, width, motion), largest, room)
    if rows is None:
        return []
    at = _num(snap.get("disk_at")) if any(isinstance(t.get("disk"), dict) for t in teams) else None
    right = _free(snap) + _c(f" · {_dur(now - at) if at is not None else '?'} ago", "dim")
    return _box(_c("DISK", "blue bold"), rows, width, right=right)
