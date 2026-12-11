# 0110. G7 blames by cover and never on a failed receipt

Date: 2026-12-09

Decided by: creator #28865, marked REQUIRED (from Orc-Tessera #28863), ordered by Orc-Codeteam-jj #28867 as
g7-blame-by-inputs. Written into the spec by Designer-CodeteamJJ on Coord-land #28999. Land's pick is taken for
points 1 and 3. Point 2 is narrowed, as "My readings" below says.

## What changed in the spec

- §8 step 3 (G7) gains "On a team that tests through ccjin". Three rules hold for G7's ccjin checks, before any
  failure is traced:
  1. A check whose run ends `flaky`, where flaky does not count for it, runs once more with `ccjin run --fresh
     <check>` on the same tree. That run's verdict stands, and there is no third run.
  2. A receipt that records `failed`, or an uncounted `flaky`, never answers G7 or a run made for its verdict: G7
     again after a send-back, the base run and the one-out runs. Such a check runs fresh. A `proven` receipt still
     answers.
  3. A squash goes back for a failing check only when a path its diff touches lies in that check's cover, the set
     ccjin hashes for the check's receipts. This holds on every route of the step. A failure that leaves no squash to
     blame is traced to no squash and takes the base-run route.
- §11 "A G7 failure traced to no squash" and "The base run" say that only a `proven` receipt answers there.
- §12's G7 row names the cover and the fresh run.

## Why

At tessera, G7 sent Ting's final parity squash (wstutwnn) back for a failure in a tessera-server check that ccjin
marked flaky (`cli_codegraph_dir.rs:321`, receipt 49d6d108a2663fff). The squash changed only string literals under
`crates/tessera/tests/parity`, which that binary never compiles. The step blamed it because its zone owned the
failing code. The next G7 then answered the check from the failed receipt without running it, so the same verdict
came back with nothing run. Creator moved the receipt aside by hand so the check would run again.

G7 already picks its checks by the files they cover (ADR 0041). Blaming by the same cover makes the send-back agree
with the reason the check ran. A squash that touches no path in a check's cover cannot change what that check sees:
ccjin keys the check's receipt on the same files with that squash or without it.

## My readings, not Bob's words

- **Point 2 is narrower than land's pick.** Land proposed `--fresh` on every base run and every G7 run again. The
  requirement bars only a failed receipt. A `proven` receipt still answers, as §11 already has it for the base run
  ("so often nothing runs"), and as Dan's charter has it ("every other check is answered from its Code Chi Jin
  receipt").
- **A `flaky` receipt counts as failed for point 2** wherever flaky does not count for the check, since ccjin calls
  such a check not proven (SPEC-jin §9).
- **"Traced to no squash", not "placeless".** Land called a failure no squash is left to blame "placeless". In §11,
  a failure that names no place is one no file names, and it is filed to orc. A failure in a check whose cover no
  squash meets still names its file and its owning zone, so it takes the traced-to-no-squash route: the base run,
  then a fix order to the owning zone, or one squash out at a time when the base passes.
- **No third run.** From Bob's flaky rule in SPEC-jin §11 (2026-11-28: "avoid lopping and deferrals"), and ccjin
  never reruns twice either.

The freeze limit (creator #25410 (4)) holds. Rule 1 passes a check only on a whole fresh run that is `proven`. Rule 2
adds runs. Rule 3 sends a failure to the base run in place of a squash. That run publishes only when the failure
fails on the base too, and otherwise finds the squash to send back by taking one squash out at a time. So a failure
the batch caused still never publishes.

Note, 2026-12-09 (Coord-land #29034): rule 3 now says how it meets a set. A set is blamed when any member's diff
touches the failing check's cover, and then goes back whole, as §17 already had it for any failure G7 traces to a
member. Rule 3's "only when" read alone would have kept a member outside the cover on integration, splitting a set
that compiles only together.

Note, 2026-12-10 (creator #29792, REQUIRED, from moot #29753, #29755, #29775 and #29783 and Orc-Jin #8183;
Orc-Codeteam-jj #29801 and #29802; creator #26919 item B, deferred at the switch): §6 step 2 now gives G4 rule 2. A
check whose last receipt records `failed`, or `flaky` where flaky does not count, runs again with `ccjin run --fresh`
instead of answering G4 from that receipt. `codeteam-land zit <zone> --fresh` runs every check G4 selects fresh. At
moot a check failed on a machine fault (a full disk, memory run out). zit then replayed it at every run ("nothing it
covers has changed; not run again") with no way out, and a develop fix waited behind it. G4 had only G7's half of
the rule; the reasons are the same. No check runs less: a fresh run can only fail again or pass on its own tests, and
a `proven` receipt still answers, so the charter's "a check runs again only when the files it covers have changed"
still holds for every check that passed.
