from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_absorb(team, a):
    """Absorb a request folder's unsaved changes into the request's own commits that last touched those lines (SPEC
    v5.5 §4 step 4): the commits after its recorded start (zone_boundary, else base) through @, less a set member's
    partner side, the range fold --wo and the join read. Exit 5 under a history other than "jj", with no jj call
    (under ccwuji the lead runs `ccwuji absorb`), or for a work order that is not a request folder. A set member reads
    its partners' side and absorbs under its zone's ZIT lock, since a partner's join can rewrite those commits."""
    host.require_v55("absorb", team)
    if (history := host.codeteam_jj.history()) != "jj":
        host.die(f"absorb {a.wo}: not available under history {history}: the lead runs `ccwuji absorb` there")
    rec = team.wo(a.wo)
    if "workspace" not in rec:
        host.die(f"absorb {a.wo}: {a.wo} is not a request folder")
    folder = rec["tree"]
    cfg = host.jj_config(team)
    boundary = rec.get("zone_boundary") or rec["base"]
    in_set = bool(rec.get("merge_parents", [])[1:])
    lock = host.codeteam_jj.zit_lock(team.repo, rec["bookmark"]) if in_set else host.nullcontext()
    with lock, host.jj_failures(f"absorb {a.wo}"):
        # @, not @- as fold takes: absorb's source is @, and jj absorb only moves changes into ancestors of it.
        bound = host.partner_bound(folder, rec, cfg) if in_set else []
        own = f"({boundary}..@)" + (f" ~ ::({'|'.join(bound)})" if bound else "")
        # No --ignore-working-copy: absorb must snapshot @ to see the unsaved changes.
        done = host.codeteam_jj._jj(["absorb", "--into", own], folder, cfg, None)
    print(f"absorb {a.wo}: into {own}")
    for out in (done.stdout, done.stderr):
        if out.strip():
            print(out.strip())
