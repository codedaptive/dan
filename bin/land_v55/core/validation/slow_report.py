# slow_report: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def slow_previous(team, h):
    """(last survey's commit or None, its rows, the sites already reported, every site seen over the line) from
    <team>/land/slow-compile.json. The first format was a bare list of rows: its commit is the last validation that
    could have surveyed, and every site in it counts as reported and seen, so the first survey under the new rule names
    only what is new to the code."""
    p = team.dir / "slow-compile.json"
    data = json.loads(p.read_text()) if p.exists() else {}
    if isinstance(data, list):
        prev = next((row["commit"] for row in reversed(validation_rows(team))
                     if row.get("result") in ("pass", "fail") and row.get("commit") != h), None)
        sites = {slow_site(*r[:3]) for r in data}
        return prev, data, sites, set(sites)
    rows = data.get("rows", [])
    reported = {tuple(x) for x in data.get("reported", [])}
    seen = {tuple(x) for x in data.get("seen", [])} | {slow_site(*r[:3]) for r in rows} | reported
    return data.get("commit"), rows, reported, seen


def slow_changed(team, prev, h):
    if not prev:
        return None
    r = git(team.repo, "diff", "--name-only", prev, h, check=False)
    return set(r.stdout.split()) if r.returncode == 0 else None


def slow_report(team, a, h):
    """The slow-compile survey of one validation run on alphallm: every Swift function or expression over [land.alphallm]
    slow_ms, from the run's log; written to <team>/land/slow-compile.md (worst first, one row per site) and, when
    sites are new to the code (slow_new), a NOTE to the orchestrator. Code to review for compile speed, not failures."""
    r = ssh(a, f"grep -h 'ms to type-check' ~/land-check-logs/{h}.log 2>/dev/null | sort -u", timeout=300)
    sites = {}
    root = a["path"].rstrip("/").replace("~", "")
    for line in r.stdout.splitlines():
        m = SLOW_RE.match(line.strip())
        if not m:
            continue
        path = m["path"]
        for cut in ("/^src/", "/landing/mootx01-ee/", root + "/"):
            if cut in path:
                path = path.split(cut, 1)[1]
                break
        key = (path, int(m["line"]), m["what"])
        sites[key] = max(sites.get(key, 0), int(m["ms"]))
    prev, prev_rows, reported, seen = slow_previous(team, h)
    rows = sorted(([*k, v] for k, v in sites.items()), key=lambda x: -x[3])
    new = slow_new(rows, prev_rows, reported, slow_changed(team, prev, h), seen)
    reported |= {slow_site(*r[:3]) for r in new}
    seen |= {slow_site(*r[:3]) for r in rows}
    (team.dir / "slow-compile.json").write_text(json.dumps({
        "commit": h, "rows": rows, "reported": sorted(map(list, reported), key=str),
        "seen": sorted(map(list, seen), key=str)}) + "\n")

    def table(rs):
        return ["| ms | Zone | Where | What |", "|---|---|---|---|"] + [
            f"| {ms} | {zone_of_file(team, path) or '-'} | `{path}:{ln}` | {what} |" for path, ln, what, ms in rs]
    lines = [f"# Slow to compile: Swift code over {a.get('slow_ms')} ms to type-check",
             f"", f"Validation of landing {h[:10]} on alphallm, {now()}. Review these for compile speed (spec: "
             "Bob, 2026-11-07); they are not failures.", ""]
    if new:
        lines += [f"## New to the code ({len(new)})", "", "In a file changed since the last survey"
                  + (f" ({prev[:10]})" if prev else "") + " and not over the line in it, or over the line in two "
                  "surveys running for the first time.", "", *table(new), "", f"## All ({len(rows)})", ""]
    (team.dir / "slow-compile.md").write_text("\n".join(lines + table(rows)) + "\n")
    if new:
        top = "; ".join(f"{p}:{l} {w} {m}ms" for p, l, w, m in new[:5])
        team.notify(team.c("orchestrator", "orc"), "NOTE",
                    f"Slow-compile survey (alphallm validation {h[:10]}): {len(new)} Swift site(s) new to the code "
                    f"over {a.get('slow_ms')} ms to type-check (in a file changed since the last survey, or over in "
                    f"two surveys running), {len(rows)} in all. Worst new: {top}. Report: "
                    f"{team.dir / 'slow-compile.md'}. Route each to its zone as review work when it suits.")
