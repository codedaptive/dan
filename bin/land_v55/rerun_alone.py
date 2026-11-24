from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def rerun_alone(team: Team, a: dict, C: str, name: str) -> str | None:
    """Run validation test `name` once more, alone, at C on tier a (SPEC v5.5 Stage 7 step 5, creator #7311: else one
    rerun), into a log of its own so C's kept log stays. A steps tier reruns its suite with --only, so `name` is a
    step (today a folder step, "<group> tests (<folder>)") run alone after the suite; a tier with a `rerun` template
    runs it with {test} filled in; any other tier cannot rerun it alone. Returns "pass", "fail" or "hung"; None when
    `name` could not be run again (no way for this tier, or the run gave error or toolchain)."""
    test = host.shlex.quote(name)
    if a.get("steps"):
        suite = f"{a['suite']} --only {test}"
    elif a.get("rerun"):
        suite = a["rerun"].replace("{test}", test)
    else:
        return None
    log = f"{C}.rerun-{host.hashlib.sha1(name.encode()).hexdigest()[:8]}"
    result = host.check_at(team, a, C, "validation", suite=suite, log=log)["result"]
    return result if result in ("pass", "fail", "hung") else None
