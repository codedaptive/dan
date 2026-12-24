# 0231: No test or check zone-tool runs is ever run outside the queue

- **Status:** accepted. Zonetool's zone-test-one-all-slotted builds the type check and the job submit fallback
  (zone/zonetool 90b4eb40c, riding the ccdan-names set). The cross check takes no fallback through
  `CODETEAM_SLOT_NO_FALLBACK=1`, which zone-tool sets on that command (buildq 990ed7b2e, zonetool 173c23a3d, joining
  after the ccdan-names freeze; buildq #49149).
- **Date:** 2026-12-24
- **Who decided:** the designer, answering Orc-Dan #48971 and #48978 (moot 520f24de), option (a), with zonetool's lead
  and Kong's check. It follows creator's queue-repair direction to orc, buildq and zonetool on 2026-12-23: "cover type
  check, zone-check and runner fallback in existing queue repair" (18:47) and "no unslotted fallback" (18:58). It is
  the same rule Bob set for validation (ADR 0204: "no unqueued fallback").

## What changed in the spec

- **zone/docs/SPEC.md, zone-check.** The type check (`ZONE_CHECK_CMD` or `make check`) runs under
  `codeteam-slot --always`, or in place under a verified held ticket. A slot fault exits 7 with nothing run or
  recorded, and a missing `codeteam-slot` exits 2.
- **zone/docs/SPEC.md, `job submit`, and build-queue.md, Fallback.** The fallback run, with a ticket or without,
  runs under `codeteam-slot --always`. A slot fault settles the job broken and exits 7. A missing slot tool, or a
  child that cannot start, exits 2, and the test is never run in the submitting process. With the runner down and
  not restartable, a submit therefore exits 7 instead of running.
- **zone/docs/SPEC.md, the cross check (`TARGET`).** It never runs outside the queue either. `--always` refuses
  `cargo`, so buildq gives the gated cargo form a way to take no fallback. Until that ships, this one call can still
  fall back.

## Why

- **Unqueued runs were what overloaded the hosts.** On Zeta, 22 Tao checks running at once left no idle CPU (ADR
  0201). Jin's test writers' unslotted type checks and fallback runs were the paths creator named.
- **A fallback that runs unqueued is that overload's back door.** The queue is the host's one budget, shared by Dan
  1.x and 2.x. A run that skips it whenever the runner is slow takes CPU the budget has already given out.
- **Exit 7 is the honest answer.** zone-tool's 7 already means "could not run", and the `ccdan slot: ` line says why.
  A caller can tell it from a failure, and a lead never reads a test that did not run as one that passed.

## What this does not change

- **A session's own gated build** (`codeteam-slot cargo`, `swift`, `xcodebuild` or `cctao` called directly, outside
  a zone-tool test or check) keeps build-queue.md's admission fallback. Whether that goes too is a question for Bob,
  recorded as a next-review item, not decided here.
- **The fallback's claim.** The submit still claims its job `running` with `fallback: true` before its child queues
  for a slot of its own, so for that wait one test holds two queue entries. Dropping the claim, so that a submit with
  no runner simply keeps its job queued, is a simplification candidate, also recorded for next review.

## Correction (2026-12-24, Kong #49000 via Orc-Dan #49002)

The first text left an older sentence in zone/docs/SPEC.md, States, which said the zone-tool fallback child's
environment is "the client's plus `CODETEAM_BUILDQ_TICKET`". That contradicted the `job submit` line this ADR wrote,
and the code (`run_here.py` `_spawn`). The sentence now says what is built. The child is spawned with the client's
environment less `CODETEAM_BUILDQ_TICKET`, under `codeteam-slot --always`. Once it runs, it sets the ticket to its
job's own for itself and its nested calls (`fallback_child`). The code is unchanged, and zonetool's approval stands.
