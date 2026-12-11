# 0106: A conflict only on receipt files is settled, not refused

Date: 2026-12-08

## What changed in the spec

SPEC v5.5 §11, new bullet "A conflict only on receipt files": on a ccwuji team, a join, a squash or a zone's move
after a publish that conflicts only on files under `validation/jin/` or `.jin/` is settled by the landing script.
Each such file takes the version on the branch being moved onto, or is removed where that branch has none. A
conflict in any other file stops the step as before. It holds until Wuji 0.9.3 stops treating receipts as renames.

## Why

ccjin renames a receipt on every run, so two lines of work that ran the same check from one base receipt always
conflict on it (rename/rename). Teams stopped on it after the switch: a zone could not move or squash until someone
rebuilt it by hand (jin #27435, tessera #27425). Creator settled joins this way by hotfix
(`share/codeteam_jj_join.py` `_settle_receipts`) and made the same for squash and after-publish REQUIRED
(creator #27493 (3)). The spec had no line for it, so this one is written before land's code goes to Kong.

No gate is dropped. A receipt records a run, not work, and a settled join counts as moved, so the request's tests
run again.

## Who decided

Designer-CodeteamJJ, on creator #27493 (3).

Later, on 12-08 (Coord-shared #27527, from the receipts-settle order's preflight): `ccwuji resolve` settles only a
step that ccwuji pauses, and the move after a publish leaves a conflicted zone where it was, with nothing paused
(`share/codeteam_jj_ccwuji_move_zones.py:111-115`). The spec now says how such a step is settled: the script commits
on the zone, under its ZIT lock, the receipt files as the branch being moved onto holds them, and runs the step
again, writing its records from that run's answer. The commit holds receipt files only, so no work enters the zone
by it. A step this still does not settle stays as it is today and waits for Wuji 0.9.3. That is my reading of the
bullet's "the landing script settles it"; the outcome is unchanged.

Later still, on 12-08 (Coord-land #27635, from Kong's in-loop check on land's squash-settle-receipts): the paragraph
above was wrong for the move after a publish. Shared pinned ccwuji 0.9.1 (Coord-shared, 22:34): `ccwuji
after-publish` replays a zone commit by commit, so a receipts commit at the zone's tip never reaches the commits
that conflict, and no script settles that move before Wuji 0.9.3. The spec now says so: the zone stays where it was,
its coordinator is told the conflicts are receipts only and that 0.9.3 settles them, and its squash still goes on.
The settle the paragraph above describes holds for a squash, a rework or a fold on a zone still on the old base,
which shared built (take origin's receipts, commit them, squash again). Creator's ask (#27493 (3)) named the
after-publish path too; that part waits for Wuji 0.9.3, which carries the receipts setting. The zone is not stuck
meanwhile, since its squash is settled.

Later, on 12-09 (Orc-Codeteam-jj #28129, from Nagatha #28116): G6 joins the list. The first multi-zone ccwuji batch,
the jj-removal callers' batch, split at G6: zonetool, land and runtime came back conflicted only on receipts under
`validation/jin/` (zone-tests, tests-unit, tests-runtime). Their squashes, cut from one base, had each renamed the
same receipts, so every batch of zones that ran the same checks would split the same way until Wuji 0.9.3. The
reason given above holds at landing too: a receipt is a record of a run, not work. A member that conflicts only there
keeps integration's version, or loses the file where integration has none, and lands. The squash Kong approved is
not changed: any settling is a receipts-only commit on integration inside the landing, as the docs stamp is. No test
is lost, since G7 runs in full on the batch's tree and records its own receipts, and ccjin answers a check from a
receipt only when the receipt's code is the code in the tree.

Corrected the same day (Orc-Codeteam-jj #28148, from land #28147): the settle at G6 cannot be a receipts-only
`ccwuji commit-files` on integration. Land proved on ccwuji 0.9.1 that when the conflicted squash is the first or
only one landed, `ccwuji land` leaves no landing in flight, and commit-files then refuses. Wuji 0.9.3 settles it
itself: every landing merge settles receipt paths to the integration tip's side once the repository lists its
receipts (Wuji SPEC-land 01, ADR 0066 there; `ccwuji init --receipts`). The spec now names that, and says that
until 0.9.3 such a squash goes back as conflicted, its coordinator told the conflicts are receipts only. From 0.9.3
the outcome is the one above, and the squash Kong approved is still not changed.
