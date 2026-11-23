from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# tn writes its receipts under validation/tensile/ (SPEC-tatertot-stage5 §5, §2 G1); root: names that folder at the repo root.
_RECEIPTS = 'root:"validation/tensile"'


def carry_receipts(team, rec: dict, cfg: Path) -> None:
    """Put the tn receipts a request folder's `@` holds (new, changed or deleted) into the request's commits.
    Receipts are work and ride the request's commits to the zone (S-92), so join must not refuse them as uncommitted.
    A team whose root files lack tensile.toml (the marker of a team that runs tn, §5), or a folder gone, costs no jj
    call. When `@-` is one commit not yet in the zone, the receipts are squashed into it; when it is one commit the
    zone already holds, they are committed as a receipts-only commit of their own (`jj commit` with their paths, the
    rest staying in the new `@`), since a zone commit is never rewritten. A set member's bare partner merge has two
    parents and is left alone. With no receipt change in `@` nothing is squashed, since jj rewrites `@-` even for a
    squash that moves nothing (checked on jj 0.47.1)."""
    tree = host.Path(rec["tree"])
    if "tensile.toml" not in (team.c("root_files", []) or []) or not tree.is_dir():
        return
    if not host.codeteam_jj._jj(["diff", "-r", "@", "--name-only", _RECEIPTS], tree, cfg, None).stdout.strip():
        return
    in_zone = f'if(self.contained_in("::{rec["bookmark"]}"), "in", "out") ++ "\\n"'
    parent = host.codeteam_jj._log(tree, "@-", in_zone, cfg, None)
    if parent == "out\n":
        host.codeteam_jj._jj(["squash", "--from", "@", "--into", "@-", "--use-destination-message", _RECEIPTS], tree,
                             cfg, None)
    elif parent == "in\n":
        host.codeteam_jj._jj(["commit", "-m", "receipts", _RECEIPTS], tree, cfg, None)
