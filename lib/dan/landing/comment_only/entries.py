from collections.abc import Iterable

from dan.landing.reach.paths import touches_zone
from dan.landing.shared.commands import TRAILER
from dan.paths.env_name import env_name


def hang_settings(cfg: dict) -> dict[str, str]:
    return {
        env_name("CODETEAM_HANG_WINDOW"): format(cfg.get("hang_min", 10) * 60, "g"),
        env_name("CODETEAM_HANG_CPU_PCT"): format(cfg.get("hang_cpu_pct", 1), "g"),
    }


def units_pass(codes: Iterable[int]) -> bool:
    """Every scheduled unit step needs a passing commit record; no steps need no evidence."""
    return all(code == 0 for code in codes)


def queue_entry(
    wo: str,
    tip: str,
    base: str,
    zones: Iterable[str],
    queued: str,
    members: list[tuple[str, str]] | None = None,
    files: list[str] | None = None,
) -> dict:
    """files: the files the entry changed, given when it owes Stage 2's integration step, which queue-run runs once
    for every ready entry that owes it ("integration": "owed"; rule 13, D554)."""
    entry = {
        "wos": [wo],
        "wo": wo,
        "tip": tip,
        "base": base,
        "zones": sorted(zones),
        "queued": queued,
        "state": "waiting",
        "review": "pending",
    }
    if members is not None and len(members) > 1:
        entry.update(wos=[w for w, _ in members], tips=[[w, t] for w, t in members])
    if files is not None:
        entry.update(integration="owed", files=list(files))
    return entry


def entry_members(entry: dict) -> list[tuple[str, str]]:
    return [(w, t) for w, t in entry["tips"]] if "tips" in entry else [(entry["wo"], entry["tip"])]


def units_to_rerun(zone_dirs: dict[str, list[str]], members: list[tuple[str, list[str]]]) -> list[str]:
    zones = []
    for zone, files in members:
        if zone not in zones and touches_zone(zone_dirs, files, zone):
            zones.append(zone)
    return zones


def merge_chain(
    old: str, members: list[tuple[str, str]], merge_one
) -> tuple[list[tuple[str, str]], list[str], str | None]:
    commits = []
    for wo, tip in members:
        commit, files = merge_one(old, wo, tip)
        if commit is None:
            return [], files, wo
        commits.append((wo, commit))
        old = commit
    return commits, [], None


def landing_message(wo: str, zone: str, log_text: str) -> str:
    return f"{wo} ({zone})\n\n{log_text}\n\nWork-Order: {wo}\nZone: {zone}\n{TRAILER}\n"


def overlapping(
    zone_dirs: dict[str, list[str]],
    landings: Iterable[tuple[str, list[str]]],
    zones: Iterable[str],
    doc_suffixes: Iterable[str],
) -> list[str]:
    hits = []
    for wo, files in landings:
        code = [f for f in files if not f.endswith(tuple(doc_suffixes))]
        if wo not in hits and any(touches_zone(zone_dirs, code, z) for z in zones):
            hits.append(wo)
    return hits


def recheck_row(M: str, wo: str, overlapping_wos: Iterable[str], zones: Iterable[str], time: str) -> dict:
    return {"time": time, "M": M, "wo": wo, "overlapping": list(overlapping_wos), "zones": sorted(zones)}
