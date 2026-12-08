# docs_pass: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def docs_pass(team, row, rec):
    """After one landing (Bob, 2026-11-09: the changing lines leave the documents). Nothing is written to the repo here:
    the level each governed document needs is recorded in land/docs-pending.jsonl, and promotion (v5.4) stamps versions
    and dates and writes the changelog entries once (stamp_docs; v5.5 stamps from the published rows, in the landing
    under "ccwuji" (stamp_in_landing) or at G8 (stamp_after_publish)). The level is the one the work order states
    (stated_levels); a document whose version the work order set by hand is left to it; otherwise the tool judges (judged_docs): MAJOR for removed or changed public
    declarations and MINOR for added ones on the zone's SPEC and INTERFACE, PATCH for a governed document that changed.
    A zone's SPEC and INTERFACE move together. Also here: dependency changes are recorded for dependent zones
    (tell_dependents), and missing Markdown file references are reported. Returns the row, or None."""
    landed, prev = row["hash"], row["range"].split("..")[0]
    files = [f for f in out(team.repo, "diff", "--name-only", prev, landed).splitlines() if f]
    zd = zone_docs(team, team.repo, rec["zone"])
    try:
        tell_dependents(team, rec, landed, [f for f in zd if f in files])
    except OSError:
        pass
    cfg = team.cfg.get("docs") or {}
    if not cfg.get("enabled"):
        return None
    # broken file references it added to Markdown, not those already on a line it edited (file only, no line numbers)
    tracked = out(team.repo, "ls-tree", "-r", "--name-only", landed).splitlines()
    names = {}
    for t_ in tracked:
        names.setdefault(os.path.basename(t_), []).append(t_)
    md_diff = out(team.repo, "diff", "-U0", prev, landed, "--", "*.md").splitlines()
    added = [line[1:] for line in md_diff if line.startswith("+") and not line.startswith("+++")]
    removed = [line[1:] for line in md_diff if line.startswith("-") and not line.startswith("---")]
    broken = missing_file_refs(added, tracked, names, removed)
    if broken:
        team.notify(f"Coord-{rec['zone']}", "NOTE", f"{rec['wo']} landed with Markdown naming files that do not exist: "
                    f"{', '.join(sorted(set(broken))[:12])}. A file name or path is enough; fix them in your next work order. A name "
                    f"that is not this repository's (another repository's file, one inside a package) is right as written: "
                    f"put {EXTERNAL_MARK} on its line and this check skips the line.")

    api = rec.get("api") or {}
    per, general = stated_levels(team, prev, rec.get("tip"), rec)
    docs, together = judged_docs(team, prev, landed, files, zd, per, general, api)
    if not docs:
        return None
    own = [x for x in out(team.repo, "log", "--no-merges", "--format=%s", f"{prev}..{rec['tip']}").splitlines() if x.strip()] \
        if rec.get("tip") else []
    api_txt = "; ".join(f"{k.capitalize()}: {', '.join(v)}" for k, v in api.items() if v and k != "error")
    entry = (own[-1] if own else rec["wo"]) + (f" ({api_txt})" if api_txt else "")
    pend = {"time": now(), "wo": rec["wo"], "zone": rec["zone"], "hash": landed, "docs": docs,
            "together": together, "entry": entry}
    with open(team.dir / "docs-pending.jsonl", "a") as fh:
        fh.write(json.dumps(pend) + "\n")
    return pend
