from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def carry_receipts(team, rec: dict, cfg: Path) -> None:
    """Put the ccjin receipts a request folder's `@` holds (new, changed or deleted) into the request's commits.
    Receipts are work and ride the request's commits to the zone (S-92), so join must not refuse them as uncommitted.
    A team whose root files lack jin.toml (the marker of a team that runs ccjin, §5), or a folder gone, costs no jj
    call. The request's head is the one head of `(<zone> | <partner_bound>)..@-`, the commit set_join joins as `last`
    (partner_bound: the partner commits G1 last ran with, their current versions and the partner zones; a record
    without merge_parents is bounded by the partner zones alone): when there is one, the receipts are squashed into its current commit (current_commits), and jj rebases `@` (a set member's partner
    merge included) onto the result. With no head and `@` on one parent, that parent is the zone's and is never rewritten, so the
    receipts become a receipts-only commit of their own (`jj commit` with their paths, the rest staying in the new
    `@`). Anything else is left for join to refuse. With no receipt change in `@` nothing is squashed, since jj
    rewrites the target even for a squash that moves nothing (checked on jj 0.47.1). Under history "ccwuji" a ccjin
    team's join is refused (exit REFUSED, one line on stderr) before any jj call, since receipts have no git form
    there."""
    jj, tree = host.codeteam_jj, host.Path(rec["tree"])
    if not host.runs_ccjin(team):
        return
    if jj.history() == "ccwuji":
        host.die("join refused: ccjin receipts have no git form under history ccwuji yet, and this team's [land] "
                 "root_files holds jin.toml")
    if not tree.is_dir():
        return
    if not jj._jj(["diff", "-r", "@", "--name-only", host.RECEIPTS], tree, cfg, None).stdout.strip():
        return
    zones = "|".join([rec["bookmark"], *(host.partner_bound(tree, rec, cfg) if "merge_parents" in rec
                                         else (f"zone/{p}" for p in rec.get("partners", [])))])
    head = jj._log(tree, f"heads(({zones})..@-)", jj._LIST_COMMITS, cfg, None).split()
    if len(head) == 1:
        jj._jj(["squash", "--from", "@", "--into", host.current_commits(tree, head, cfg)[0],
                "--use-destination-message", host.RECEIPTS], tree, cfg, None)
    elif not head and len(jj._log(tree, "parents(@)", jj._LIST_COMMITS, cfg, None).split()) == 1:
        jj._jj(["commit", "-m", "receipts", host.RECEIPTS], tree, cfg, None)
