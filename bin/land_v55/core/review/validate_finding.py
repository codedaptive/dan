# validate_finding: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def validate_finding(team: Team, a, in_feature: set[str], *, backlog: bool = False) -> None:
    missing = [k for k in ("zone", "where", "severity", "kind", "what") if not getattr(a, k)]
    if not a.wo and not backlog:
        missing.append("wo")
    if missing:
        die("finding needs " + ", ".join(f"--{k}" for k in missing))
    bad = [w for w in a.wo if w not in in_feature]
    if bad:
        die(f"{', '.join(bad)}: not landed work orders of feature {a.feature} ({', '.join(sorted(in_feature))}); "
            "every finding names the work orders it is about")
    if a.zone not in team.zones and a.zone != "orc":
        die(f"unknown zone {a.zone}")
