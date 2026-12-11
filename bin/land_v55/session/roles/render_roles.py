from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def _jin_checks_refusal(n, r):
    """Why lane `n` of a ccjin team cannot be rendered, or None. Any lane's jin_checks, pinned ones included, must
    hold a non-empty `unit` list of check ids, which select its unit checks. An owns lane (an owns list, or the whole
    repo) has nothing else, since "." selects every zone's checks and a folder path misses the owned files outside it
    (SPEC-tatertot-stage5 §1); a pinned lane (a read-only checkout of another repo's ref) owns no zone, so it may go
    without."""
    checks = r.get("jin_checks")
    if checks:
        unit = checks.get("unit") if isinstance(checks, dict) else None
        if not (isinstance(unit, list) and unit and all(isinstance(x, str) for x in unit)):
            return f"lane '{n}': jin_checks.unit must be a non-empty list of check ids"
    elif (r.get("owns") or r["path"] == ".") and not r.get("ref"):
        return (f"lane '{n}': a ccjin team's owns lane needs `jin_checks` with its unit check ids in the manifest "
                "(jin_checks = { unit = [...] }); `ccjin run <path>` cannot select one owns zone "
                "(SPEC-tatertot-stage5 §1)")
    return None


def _lane_template(t, n, r):
    """The role template for lane `n`, or exit naming the lane when there is none or a ccjin team's lane cannot
    select its unit checks."""
    if host.runs_ccjin(t) and (refusal := _jin_checks_refusal(n, r)):
        host.sys.exit(refusal)
    if host.landing(t) and not r.get("ref"):
        # every landing lane, zone or owner, lands the same way: zone-v55.md, which only [land] v55 selects.
        # zone.md is the push-up role, so a landing lane never falls back to it.
        tpl = host.land_template(t, host.ROLES_DIR, "zone")
        if tpl is None:
            host.sys.exit(f"lane '{n}': no role template {host.ROLES_DIR / 'zone-v55.md'}" if host.land_v55(t)
                          else f"lane '{n}': no landing role template; a landing lane needs [land] v55")
        return tpl
    tpl = host.ROLES_DIR / ("lane-owner.md" if r["role"] == "owner" else f"{r['role']}.md")
    if not tpl.exists():
        host.sys.exit(f"lane '{n}': no role template {tpl}")
    return tpl


def render_roles(t, team):
    host.sync_lanes(t, team)
    lanes = team["lanes"]
    # every lane's template is resolved before any role file is written, so a refused render writes no role file
    tpls = {n: _lane_template(t, n, r) for n, r in lanes.items()}
    outd = t.home / "roles"
    outd.mkdir(parents=True, exist_ok=True)
    common = host.common_values(t)
    rows = "\n".join(
        f"| `{n}` | {r['role']} | `{r['path']}` | {r['job'] or '-'} | `{t.lane_channel(n)}` |"
        for n, r in lanes.items())
    arows = "\n".join(
        f"| `{n}` | {a.get('job', '')} | `{t.assistant_cwd(n)}` | `{t.assistant_channel(n)}` |"
        for n, a in t.assistants.items()) or "| - | - | - | - |"
    lrows = "\n".join(f"| `{o}` |" for o in t.links) or "| - |"
    orc = host.render((host.ROLES_DIR / "orchestrator.md").read_text(), {
        **common, "lane_rows": rows, "assistant_rows": arows, "link_rows": lrows,
        "promotion": host.promotion_text(t), "cwd": t.repo,
        "start_lanes": (
            f"4. Start the lanes {t.batch} at a time: run `{t.cmd('launch')} <lane>` for the next "
            f"{t.batch} lanes in the table, wait until each of them posts DONE on its channel, "
            f"then start the next {t.batch}.\n5. When every lane has posted DONE, report the set to the user."
            if t.batch else "4. Wait for each lane's DONE on its first task, and report the set to the user.")})
    if host.landing(t):
        orc = host.re.sub(r"- `push-up` runs the gate.*?\n- A lane that needs another lane's push runs `await`; codeteam wakes it\. You do not relay pushes\.",
                     (host.LAND_ORC_BULLETS_V55.format(
                         land=host.land_cmd(t), approval=host.LAND_ORC_APPROVAL_V55[host.approval_mode(t)],
                         findings=host.LAND_ORC_FINDINGS_V55[host.review_mode(t)])
                      if host.land_v55(t)
                      else host.land_orc_bullets(t)).replace("\\", "\\\\"), orc, flags=host.re.S)
        orc = orc.replace(f"- When every push of a feature is on `{t.exchange}`, one REQUEST to {t.guard or t.orc_name()} naming "
                          "the feature and its lanes.\n", "")
    (outd / "orc.md").write_text(orc)
    for n, a in t.assistants.items():
        stem = a.get('role', n).lower()
        if a.get("agent") == "docs":
            tpl = host.ROLES_DIR / "docs.md"
        else:
            tpl = (host.land_template(t, host.ROLES_DIR / "assistants", stem)
                   or host.ROLES_DIR / "assistants" / f"{stem}.md")
            if not tpl.exists():
                tpl = host.ROLES_DIR / "assistant.md"
        tier = t.tier_of(n)
        extra = host.designer_landing(t) if host.landing(t) and a.get("role") == "designer" else ""
        (outd / f"{n}.md").write_text(host.render(tpl.read_text(), {
            **common, "name": n, "job": a.get("job", ""),
            "cwd": t.assistant_cwd(n), "channel": t.assistant_channel(n),
            "assistant_link_rows": "\n".join(
                f"| `{o}` | `{common['link_say']} link:{o} {n} <TYPE> <TO> <text>` |"
                for o in t.assistant_links(n)) or "| - | - |",
            "branch": t.tier_branch(tier) if tier else "its own"}) + extra)
    for n, r in lanes.items():
        pinned = bool(r.get("ref"))
        walls = (f"Files under `{r['path']}`" if r["path"] != "." else
                 "Your job, above. You share the repository with other function lanes.")
        if r["path"] == ".":   # whole-repo lanes are walled off from what other lanes own (zone guard)
            theirs = [f"`{x}` ({o})" for o, ro in team["lanes"].items() if o != n
                      for x in ([ro["path"]] if ro.get("path") not in ("", ".") else []) + list(ro.get("owns") or [])]
            if theirs:
                walls += (" Never edit what other lanes own: " + ", ".join(theirs) + "." if len(theirs) <= 8 else
                          f" Never edit what other lanes own: every other lane's folder and owned files ({len(theirs)}).")
        if r.get("owns"):
            if str(host.TOOL_DIR / "share") not in host.sys.path:
                host.sys.path.insert(0, str(host.TOOL_DIR / "share"))
            from codeteam_walls_owns import walls_owns
            walls = ((f"Files under `{r['path']}`, and these: " if r["path"] != "." else "These paths: ")
                     + walls_owns(r["owns"], t.manifest))
        if pinned:
            walls = f"Read-only checkout of `{host.lane_repo(t, r)}` at `{r['ref']}`"
        (outd / f"{n}.md").write_text(host.render(tpls[n].read_text(), {
            **common, **(host.ccjin_values(r, common["ccjin"]) if host.runs_ccjin(t) else {}),
            "lane": n, "lane_path": r["path"],
            "job": r["job"] or f"Own `{r['path']}`: its code, tests and documents.",
            "walls": walls, "guide": r["guide"],
            "worktree": host.lane_wt(t, n, r), "cwd": host.lane_cwd(t, n, r),
            "workdir_note": (f"Your session starts in `{host.lane_cwd(t, n, r)}`, a data folder outside git. "
                             f"Make code changes in your worktree `{host.lane_wt(t, n, r)}`."
                             if r.get("workdir") else ""),
            "coord": host.coord_name(n), "sleep_cmd": t.cmd("sleep"), "ledger": str(t.ledger(n)),
            "coder": t.lane_class_of(n)[2],
            "lane_branch": host.lane_branch(t, n, r),
            "unit_wt": t.unit_wt(n, "<feature>"),
            "branch_rows": host.branch_rows(t, f"`{t.prefix + n}` (yours)"),
            "lane_channel": t.lane_channel(n)}))
    for n in [*t.staff(), *lanes]:
        f = outd / ("orc.md" if n == "orc" else f"{n}.md")
        f.write_text(f.read_text() + host.folders_section(t, team, n))
    if t.local_only:
        note = ("\n## Test mode\n\nThis team is a test of codeteam. Keep all work local: "
                f"commit and merge on local branches only. `{t.base}` stands in for the "
                "default branch.\n")
        for f in outd.glob("*.md"):
            f.write_text(f.read_text() + note)
    host.say_line(f"roles: rendered for orc, {len(t.assistants)} assistants, {len(lanes)} lanes")
    host.relink_claude(t, team)     # last: the loop's reload and `codeteam2 up` render through here, so this is where existing session and zone folders get new claude-home entries
