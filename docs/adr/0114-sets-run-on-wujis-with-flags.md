# 0114. Sets run on Wuji's --with flags

Date: 2026-12-10

Decided by: creator #29627, marked REQUIRED, from Orc-Aimodel #29619. Orc-Codeteam-jj #29629 ordered it as land's
wave-b-sets-ccwuji, and asked for the spec lines in #29630. Designer-CodeteamJJ wrote them.

## What changed in the spec

- SPEC v5.5 §17. "Not yet on ccwuji" becomes "On ccwuji". The steps keep their rules, and on a ccwuji team each jj
  command in them gives way to a Wuji call. ccwuji has no verb of its own for sets: they run on the `--with` flag of
  four verbs, and on `folder release` (Wuji ADR 0047; Coord-land #29641):
  - step 2, the cut, is `ccwuji folder request ... --with`, from `wo-cut --with <zone>/<request>`;
  - step 3, the join, is `ccwuji join --with`, keeping step 3's lock order;
  - step 4, G4, is `ccwuji folder refresh <zone folder> --with` for the run, and a plain refresh after it;
  - step 5's G5 check is `ccwuji would-merge <squash> --with <partner squash>...`;
  - step 8, a member released from its set, is `ccwuji folder release`.
  Step 6, the set's landing, does not change.
- §17 "On ccwuji", "The floor": these flags, and the `WUJI_FOLDERS_WAIT_SECS` setting the landing script uses, need
  ccwuji 0.9.3, so `CCWUJI_MIN_VERSION` is raised to 0.9.3 (shared rpmkxzqk; Kong #29666, Orc-Codeteam-jj #29667).
  §11 step 1's 0.9.0 is left as the switch's condition, which it was. 0.9.3 is the installed ccwuji, so no team
  is refused by the raise.
- §8, "A landing is a batch": the clause saying no set can be named on ccwuji until wave B publishes is gone.
- §11, "On request, after a G6 split": members with no set to tie them are now the case only where no set is named.
- §11 step 1: sets under ccwuji are named as their own landing of wave B.

## Why

Since the move to ccwuji, no team could cut, ZIT-test or land a change that needs two lanes' files together.
`wo-cut`, the join, the squash and `zit` took no `--with`. At aimodel, two release changes were blocked
(judge-ne-body and fp16-screen-only), and orc carried the other lane's files by hand to get around it, which §17
forbids: "no squash carries another zone's files". Wuji has had the `--with` flags and `folder release` since ADR 0047. What was left was
codeteam's side, which land's wave B held back past the switch (creator #26955: "stop inserting work that can be
done after the switch").

The rules of §17 are Bob's (2026-11-22, #8726 (c)) and stand. A member codes and runs G1 against its partners' work,
joins only its own commits, runs G4 on the merge, and the set lands and goes back whole. Only the commands change.

Some step 3 bullets guard against jj rewriting commits under other folders: a commit a rewrite has hidden, and
other folders sitting on the request's commits. Wuji's join moves only the request's branch and folder and the
zone, so those bullets are jj's, as §11's note on Kong's fold says of jj's wait for open folders.

## Not chosen

- **Rewriting §17's steps for ccwuji alone.** jj is gone from every team (§11 step 8), but the steps' rules read the
  same under either history. One paragraph naming the verb for each step says what changed, and leaves the rules
  as Bob gave them.

## Does it need Bob?

No. Sets are Bob's stage, and this changes none of their rules. It names the history tool's verbs that carry them
on ccwuji, as §11 does for every other stage since the move (Bob through creator #25933, milestone 7).

The freeze limit (creator #25410 (4)) holds. Each set member still runs G1 on the merge with its partners, and G4 on
the zone merged with them, as before.

Note, 2026-12-10 (Coord-land #29761, with Kong, from land's sets-ccwuji-land): §17 step 6 now says who keeps an
approval when G7 sends a set back whole. A member the failure is traced to loses its approval, as any sent-back
squash does. A member it is not traced to keeps its approval at its commit and waits for the set, as step 7 already
has a withdrawn member's partners do. Land's two send-back routes disagreed: `fail_batch.py` kept such a partner's
approval, and `off_path_failure._send_back` dropped every member's. "Goes back whole" was written to keep a set from
landing in part (§8 step 3's cover rule decides whether the set is blamed, not which members leave). It was never
meant to void a review of a commit that has not changed. Not chosen: dropping it in both places. Kong would review
the partner's unchanged commit again for nothing, and that review adds no check. A partner whose own squash the
rework changes still needs a new approval, as any edit does.
