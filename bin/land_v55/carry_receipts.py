from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def carry_receipts(team, rec: dict, cfg: Path) -> None:
    """Put the ccjin receipts a request folder holds uncommitted (new, changed or deleted) into the request's
    commits. Receipts are work and ride the request's commits to the zone (S-92), so join must not refuse them as
    uncommitted. A team whose root files lack jin.toml (the marker of a team that runs ccjin, §5) costs no call. When
    every path git's status lists (modified, new or deleted) is under validation/jin/, they are saved with one
    `ccwuji save receipts` naming each path, as a `receipts` commit that join brings with the request's commits.
    ccwuji's save commits every changed path that passes its checks, named or not (Wuji SPEC-cli 02), so a folder
    holding any other change is not saved and is left for join to refuse; with no change there is no save. A refused
    save raises the seam's JjError."""
    if not host.runs_ccjin(team):
        return
    seam, tree = host.codeteam_jj, host.Path(rec["tree"])
    status = seam._git(["status", "--porcelain", "-uall", "--no-renames"], tree, cfg, None).stdout.splitlines()
    receipts = [line[3:] for line in status if line[3:].startswith("validation/jin/")]
    if receipts and len(receipts) == len(status):
        seam.save_paths(tree, receipts, "receipts", config=cfg)
