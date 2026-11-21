from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def _ledger_rows_for(t, team, feature):
    """(lane, worktree ids) from every lane ledger row, open or closed, named after the feature."""
    out_ = []
    for n, r in team["lanes"].items():
        for name, col in ((".ledger.md", 2), (".ledger-closed", 1)):
            f = host.lane_ledger_dir(t, n, r) / name
            if not f.exists():
                continue
            for line in f.read_text(errors="ignore").splitlines():
                parts = [x.strip() for x in line.split("·")]
                if len(parts) == 3 and parts[0] == feature:
                    out_.append((n, [w for w in parts[col].split(",") if w and w != "-"]))
    return out_
