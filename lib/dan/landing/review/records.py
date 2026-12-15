"""Records for landing reviews."""
import errno
import json

from dan.paths.lane import safe
from dan.ports.landing import LandingPorts


def feature_of(rec):
    """A work order's feature; one with no tag is a feature of one (Bob's condition 2)."""
    return rec.get("feature") or rec["wo"]


# features: land/features/<feature>.json

def feature_path(team, f):
    return team.dir / "features" / f"{safe(f)}.json"


def load_feature(team, f, *, ports: LandingPorts):
    try:
        return json.loads(ports.files.read_text(feature_path(team, f)))
    except (OSError, ValueError):
        return {"feature": f, "tagged": False, "done": False, "landed": [], "rounds": []}


def save_feature(team, fr, *, ports: LandingPorts):
    p = feature_path(team, fr["feature"])
    ports.files.ensure_folder(p.parent)
    ports.files.write_text(p, json.dumps(fr, indent=1) + "\n")


def review_records(team, *, ports: LandingPorts) -> dict[str, dict]:
    return {r["wo"]: r for p in sorted(ports.files.glob(team.dir / "reviews", "*.json"))
            for r in [json.loads(ports.files.read_text(p))] if r.get("stage") == 3}


def read_landing_rows(team, *, required=False, ports: LandingPorts) -> list[dict]:
    p = team.dir / "landed.log"
    return [json.loads(line) for line in ports.files.read_text(p).splitlines() if line.strip()] if required or ports.files.exists(p) else []


def landed_rec(team, wo, *, ports: LandingPorts):
    p = team.dir / "wo" / f"{wo}.landed.json"
    return json.loads(ports.files.read_text(p)) if ports.files.exists(p) else None


def set_inner_commits(team, *, ports: LandingPorts) -> set[str]:
    """The landing commits of a --with set's members before its last. Stage 4 merges a set member by member and moves
    landing once, to the last, so only that commit holds the whole set; Stages 6 and 7 never stop at the others
    (Orc-Moot #4017, D368: Stage 7 promoted GeniusLocusKit's changed API without mootx01's caller change). A row
    names its set since D368; an older one is read from its work order's landed record."""
    groups: dict[tuple[str, ...], list[str]] = {}
    for row in read_landing_rows(team, ports=ports):
        if not row.get("hash") or not row.get("wos"):
            continue
        members = row.get("set")
        if not members:
            try:
                members = (landed_rec(team, row["wos"][0], ports=ports) or {}).get("set")
            except (OSError, ValueError):
                members = None
        if members and len(members) > 1:
            groups.setdefault(tuple(sorted(members)), []).append(row["hash"])
    return {commit for commits in groups.values() for commit in commits[:-1]}


def tree_record(f, *, ports: LandingPorts):
    """A listed order can disappear during retirement or be halfway through a write."""
    try:
        return json.loads(ports.files.read_text(f))
    except OSError as error:
        if error.errno != errno.ENOENT:
            raise
    except ValueError:
        pass
    return None


def review_path(team, wo):
    return team.dir / "reviews" / f"{safe(wo)}.json"


def guard_name(team):
    return team.c("kong", team.m.get("guard", "Kong"))
