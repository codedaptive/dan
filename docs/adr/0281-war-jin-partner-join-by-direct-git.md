# WAR 0281. When Dan alone refuses a Jin partner join, Orc-Jin joins it by direct git

- **Date:** 2026-12-26.
- **Asked by:** creator #57496, recording Bob's approved temporary workaround. Written by the designer under Bob's WAR
  form (Bob, through creator, #29027, 2026-12-19): a workaround is a WAR, not an ADR. It says what it works around
  and why, what could go wrong while it stays in, the proper fix and its owner, and the files that implement it. The
  ADR with the same number retires it.
- **Status:** in force. Retire when the corrected join is deployed and proven on Alpha.
- **No code comments.** Nothing in the code names this WAR or the workaround. The record is this file.

## What it works around

Dan's set-carry join refuses some partner joins on Jin's team when nothing is wrong with the work. The causes are the
carry and set-row faults being fixed in land's set-carry-jin-loop rounds (Coord-land #57213, #57395, #57457):

- a set row with no recorded inputs;
- the partner reach test;
- the rules and tool-version comparison;
- the `./tao.toml` spelling.

Until the corrected join reaches Alpha, those refusals hold up Jin's members even when their own changes and their
product checks are good.

## The workaround

When Dan, and only Dan, refuses a Jin partner join, Orc-Jin joins that member by direct git, within these limits:

1. **Only when Dan alone refuses.** A real merge conflict, a failing test, or a review FAIL or finding is not a Dan
   refusal. The workaround is not used for any of them, and they stay visible and are handled as usual.
2. **Only the member's own changes.** The join takes the member's own commits, its own patch against its zone base,
   and nothing from partners or other requests.
3. **Only the product's Make checks.** The proof is Jin's own Make targets (Jin runs with `[land] jin = 0` checks
   through make, global rule 16). No Dan receipt is synthesized, relabelled or carried.
4. **Recorded.** Each use is one line in the commit (`Chose: WAR 0281, Dan refused <reason>`) and one NOTE from
   Orc-Jin to Orc-Dan naming the member, the refusal and the Make result, so Dan's lane sees every case its join
   refused.

## What could go wrong while it stays in

- **A real failure taken as a Dan refusal** would join broken work. Limit 1 guards against it, and each NOTE lets
  Orc-Dan check the call.
- **A partner change slipping in** would land untested composition. Limit 2 guards against it.
- **Dan's refusals going unseen** would leave the defect unfixed. The NOTE per use keeps them in front of land.
- **The workaround outliving the fix** would make a second join path permanent. The retirement below ends it.

## The proper fix, and its owner

Land's corrected set-carry join: content-equivalence restamp, recorded inputs, rules hash and cctao version compared,
normalised rules path, partner reach kept. Coord-land owns building it, and the Backporter owns porting it to Alpha.

## Retirement

When the corrected join is deployed on Alpha and a Jin partner join passes through Dan on it, Orc-Jin stops using
direct git. ADR 0281 then records the retirement.

## The files that implement it

The workaround is a procedure in Jin's repository, not Dan code. Nothing in Dan changes for it. The Dan files whose
refusals it routes around:

- `lib/dan/landing/folders/join.py` (the set-row carry at join);
- `lib/dan/landing/folders/checks.py` (`carry_tool_check`, `_carried_row`, `_carried_set_row`, `_key_matches`);
- `lib/dan/landing/folders/set_row_stands.py` (the partner reach test);
- `lib/dan/landing/folders/require_own_paths_unmoved.py`;
- `lib/dan/landing/folders/set_patches_unchanged.py`;
- `lib/dan/landing/checks/set_check.py` and `lib/dan/landing/checks/check_key.py` (the recorded inputs and key).
