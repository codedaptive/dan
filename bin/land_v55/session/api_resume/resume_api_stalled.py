from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def resume_api_stalled(t, team, reg, now=None, dry_run=False):
    now = now or host.time.time()
    statef = host.registry_file(t).parent / "api-resume.json"
    st = host.load_json(statef, {})
    due = []
    for n, e in reg.items():
        if n not in team["lanes"] and n not in t.staff():
            continue
        if e.get("state") != "awake" or not host._rt().alive(e.get("pid")) or not e.get("transcript"):
            continue
        stall = host.api_error_stall(e["transcript"])
        rec = st.get(n, {})
        if not stall:
            st.pop(n, None)
            continue
        err, when = stall
        if rec.get("err_at") != when:
            rec = {"err_at": when, "attempts": 0, "last_try": 0}
        wait = min(60, 5 * 2 ** rec["attempts"]) * 60
        if now - max(when, rec["last_try"]) >= wait:
            due.append((when, n, err, rec))
        st[n] = rec
    for when, n, err, rec in sorted(due)[:host.API_RESUME_PER_RUN]:
        if host.typed_off(t, n):
            if not rec.get("told"):
                host.say_line(f"{t.display(n)}: stalled on an API error ({err}) since "
                         f"{host.datetime.fromtimestamp(when):%H:%M}; codeteam never types into it, so it waits for you")
                rec["told"] = True
            continue
        if dry_run:
            host.say_line(f"{t.display(n)}: would resume after an API error ({err})")
            continue
        if host.type_checked(t, team, n, reg[n], host.API_RESUME_LINE.format(err=err), stop=False):
            rec.update({"attempts": rec["attempts"] + 1, "last_try": now})
            host.say_line(f"{t.display(n)}: resumed after an API error ({err}), try {rec['attempts']}")
    if not dry_run:
        host.save_json(statef, st)
