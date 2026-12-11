from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def kept_branches(t, team):
    """The team's permanent branches under Bob's rule (2026-10-23): its base, exchange and
    integration (factory teams; under [land] v55 init makes no exchange, so only an existing one is kept), landing (non-lab landing teams, v5.4), local lane branches,
    and the manifest's `branch_keep` (moot: stable/1.0.x). Under [land] v55 also zone/<lane>
    for every lane, pinned ones included, and zone/orc.
    A local landing branch whose name starts with the lane prefix also enters
    sweep_landed_branches' squash-trailer search: work on landing has landed.
    """
    keep = {t.base, *t.m.get("branch_keep", [])}
    if not t.lab:
        keep |= {t.exchange, t.integration}
        if host.landing(t):
            keep.add(host.landing_branch(t))
    keep |= {host.lane_branch(t, n, r) for n, r in team["lanes"].items() if not r.get("ref")}
    if host.land_v55(t):
        keep |= {f"zone/{n}" for n in [*team["lanes"], "orc"]}
    return keep
