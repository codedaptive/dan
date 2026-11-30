from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def relink_claude(t, team):
    """Quietly provision eligible session folders so renders pick up entries added to the claude home.
    Missing folders are skipped except v5 session folders: managed exchange- or integration-tier assistants'
    folders on a land-enabled team. Init makes those only for the assistants it sees, so render creates one
    for an assistant added after init; it creates no worktrees.
    Print one line naming folders whose provisioning changed something, or none when nothing changed.
    On an OSError creating a folder or provisioning .claude, warn with the .claude path and error and continue.

    Order, the first of a folder wins: tier checkouts (design, then integration and exchange for non-lab
    teams); managed assistants in manifest order, using their own homes unless those hold another product's
    .claude, or their v5 session folders when different from their tier checkout; then lane start folders
    (lane_cwd: on a v5.5 team, the lane's zone folder when it is ready: a jj workspace with a .git file and
    codeteam's .claude); then, on a v5.5 team only,
    each lane's existing zone folder (zwt/<lane>), skipped when its .claude exists and is not codeteam's, and
    skipped for one the start-folder step already provisioned. Init's own provisioning loops skip own-home
    assistants. External assistants are never touched."""
    seen, changed = set(), []

    def run(d: Path, memory: Path, *, create=False):
        if (not create and not d.is_dir()) or d.resolve() in seen:
            return
        seen.add(d.resolve())
        # A folder that cannot be created or provisioned must not abort the render: v2's scheduler reload
        # renders through here and would drop the manifest change. Warn and go on; the folder stays in seen
        # and is not counted as changed, even if provisioning changed something before the error.
        try:
            if create and not d.exists():
                d.mkdir(parents=True)
            if host.provision_claude(t, d, memory, quiet=True):
                changed.append(d.name)
        except OSError as e:
            host.warn(f"claude links: could not update {d / '.claude'}: {e}")

    for tier in t.tiers():
        run(t.tier_wt(tier), t.tier_dir(tier) / "agent-memory")
    for n in t.assistants:
        if t.managed(n) and not t.tier_of(n):
            home = t.assistant_home(n)
            if not host.foreign_claude(home / ".claude"):
                run(home, t.ledger(n) / "memory")
        elif t.managed(n) and t.assistant_cwd(n) != t.tier_wt(t.tier_of(n)):
            # v5: exchange and integration staff work in their session folder (those checkouts are retired)
            run(t.assistant_cwd(n), t.tier_dir(t.tier_of(n)) / "agent-memory", create=True)
    for n, r in team["lanes"].items():
        run(host.lane_cwd(t, n, r), t.ledger(n) / "memory")
    if host.land_v55(t):
        for n in team["lanes"]:
            zone = t.root / "zwt" / n
            # A lane's zone folder that checks out the repo's own tracked .claude is skipped: jj would
            # snapshot links added there, and provision_claude keeps only t.repo's own .claude.
            if not (zone / ".claude").exists() or host.ours(zone / ".claude"):
                run(zone, t.ledger(n) / "memory")
    if changed:
        host.say_line("claude links: updated in " + ", ".join(changed))
