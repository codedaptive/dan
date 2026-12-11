"""load_roster: the Claude roster (rosters/claude.csv) as role -> level, the way the catalog's generate.py reads it."""
import csv
from pathlib import Path


def load_roster(catalog: Path) -> dict[str, str | list[str]]:
    """Returns role -> "<family>-<effort>" ("opus-5.5-medium" -> "opus-medium"), or for a role with tries the levels in
    try order. A -fold role takes its base role's level."""
    out: dict = {}
    with open(Path(catalog) / "rosters" / "claude.csv", newline="") as fh:
        for row in csv.DictReader(fh):
            family, _, effort = row["primary"].rpartition("-")
            level = f"{family.split('-')[0]}-{effort}"
            if row["try"]:
                out.setdefault(row["role"], []).append((int(row["try"]), level))
            else:
                out[row["role"]] = level
    for role, value in out.items():
        if isinstance(value, list):
            out[role] = [level for _, level in sorted(value)]
    for base in list(out):
        out.setdefault(f"{base}-fold", out[base])
    return out
