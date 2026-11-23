from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# tn writes its receipts under validation/tensile/ (SPEC-tatertot-stage5 §2 G1); root: names that folder at the repo root.
_RECEIPTS = 'root:"validation/tensile"'


def carry_receipts(team, rec: dict, cfg: Path) -> None:
    """Squash the tn receipts a request folder's `@` holds (new, changed or deleted) into the request change `@-`.
    Receipts are work and ride the request's commits to the zone (S-92), so join must not refuse them as uncommitted.
    A team whose root files lack tensile.toml (the marker of a team that runs tn, §5), or a folder gone, costs no jj
    call. `@-` must be exactly one commit not yet in the zone: a set member's bare partner merge has two parents, and
    a joined commit is the zone's, so neither is rewritten. With no receipt change in `@` nothing is squashed, since
    jj rewrites `@-` even for a squash that moves nothing."""
    tree = host.Path(rec["tree"])
    if "tensile.toml" not in (team.c("root_files", []) or []) or not tree.is_dir():
        return
    if not host.codeteam_jj._jj(["diff", "-r", "@", "--name-only", _RECEIPTS], tree, cfg, None).stdout.strip():
        return
    one_new = f'if(self.contained_in("::{rec["bookmark"]}"), "in", "out") ++ "\\n"'
    if host.codeteam_jj._log(tree, "@-", one_new, cfg, None) != "out\n":
        return
    host.codeteam_jj._jj(["squash", "--from", "@", "--into", "@-", "--use-destination-message", _RECEIPTS], tree,
                         cfg, None)
