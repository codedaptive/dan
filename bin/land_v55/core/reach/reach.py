# The reach section of bin/codeteam-land, run in its namespace by land_v55/core (to be split in land-4).

# ---------------------------------------------------------------- reach

# Commits own_base built by merging incomparable bases. Such a commit is not an ancestor of HEAD, so a three-dot diff
# from it would take one merge base again and re-enter the criss-cross; changed_files diffs it two-dot.
MERGED_BASES: set[str] = set()


def changed_files(tree, base, head="HEAD"):
    span = [base, head] if base in MERGED_BASES else [f"{base}...{head}"]
    return [f for f in out(tree, "diff", "--name-only", *span).splitlines() if f]


def touches_zone(zone_dirs: dict[str, list[str]], files: Iterable[str], zone: str) -> bool:
    """The rule of share/lane_walls.py: a zone dir owns itself, what is under it, and what it matches as a
    case-sensitive glob (`*` crosses `/`, as fnmatch's does)."""
    return any(d in (".", "") or f == d or f.startswith(d + "/") or fnmatch.fnmatchcase(f, d)
               for f in files for d in zone_dirs.get(zone, []))


def in_zone(team, f, zone):
    """Test ownership, including overlapping whole-repo zones, rather than the first matching zone."""
    return touches_zone(team.zones, [f], zone)


def docs_only(files: list[str], suffixes: Iterable[str]) -> bool:
    return bool(files) and all(f.endswith(tuple(suffixes)) for f in files)
