# 0107. G1 passes a receipt ccjin made

Date: 2026-12-09

Decided by: Designer-CodeteamJJ, on land #27829 (Orc-Codeteam-jj #27678 item 2, Orc-Wuji #27637 and #27713).

## What changed in the spec

SPEC v5.5 §18 step 3 gains the bullet "Check receipts". On a team that tests through ccjin, a file a request adds or
changes under `validation/jin/` passes G1's walls check when ccjin accepts it as a receipt it made (its signature
holds and its file name is its id) for a check the team's `jin.toml` files declare, or when it is a tests list such a
receipt names. A receipt the request removes there passes when the request's commit holds such a receipt for the same
check. Any other file under `validation/jin/` or `.jin/` fails G1 as before.

## Why

Under ccwuji a request commits the receipts its runs write. They lie outside every lane's walls and match no
generated glob, so §18 step 3 failed every request that ran a check. The command-line zone guard cannot see a
script's writes (Orc-Wuji #27713: a lead's script wrote a receipt ccjin calls not valid). So the walls check, not the
guard, has to tell ccjin's own receipts from anything else, and only ccjin can say which is which.

Land proposed that a receipt pass only when `ccjin status` names it as the receipt of its check at the request's
commit. The spec asks less than that: the walls check is about who wrote a file. A receipt ccjin made at an earlier
commit of the request is still ccjin's, and ccjin answers no check from a receipt whose code has changed. Whether the
request's checks are proven at its commit is G1's tests' question. Requiring it here as well would make a lead re-run
a check it does not need, only to replace a receipt the guard will not let it remove.

A removal is allowed because ccjin renames a receipt on every run, so a new run shows as one receipt removed and
another added.

## Note, 2026-12-09 (land #27944)

Building it showed two gaps. ccjin renames a check's tests list whenever its tests change, so a removed tests list
now passes on the same terms as a removed receipt. And ccjin vouches today only for the newest receipt of each check
(`ccjin status`; `ccjin show` does not check a signature), so an older receipt cannot be told from a forged one.
The spec now says outright that a receipt ccjin gives no answer for fails G1, even where ccjin made it. The walls
stay strict until ccjin can answer for each receipt. A removed receipt is not checked again at the base: the commit
still holds ccjin's receipt for that check, so no proof is lost.

Note, 2026-12-09 (Coord-runtime #29270, from Kong's severity 1 on plan-check-receipts-out): §18's "Check receipts" now says
that no `.jin/` file passes. `.jin/` is ccjin's local store, git ignores it, and ccjin writes the receipts that go
forward only under `validation/jin/` (SPEC-jin §7). So a `.jin/` path in a request's diff fails G1, and plan-check
sends it to the same check rather than leaving it for landing. The receipt pass is for a team that tests through
ccjin. On another team, a file under either path is outside the walls like any other.
