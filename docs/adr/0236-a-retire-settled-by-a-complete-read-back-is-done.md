# 0236: a retire settled by a complete read-back is done

- **Date:** 2026-12-24
- **Status:** built in runtime's squash on develop-1.x (78e1e8ef1, decide-file-before-retire; 1c82774aa). This ADR
  writes the spec text the squash's `Chose:` line carried.
- **Who decided:** runtime chose it in the build; the designer adopts it on FIX-FORWARD qwokonzp#154 (sev 2 spec,
  orc zone), from Orc-Dan #49847. ADR 0235 is held for the blocking-rule settings draft awaiting Bob.

## What changed in the spec

SPEC v5.5 §16 step 1 gains "A retire that fails is settled by reading it back". It covers `codeteam decide` and
`codeteam milestone`:
- When a retire call fails or times out, the writer reads the subject and predicate's timeline back.
- **Settled:** a complete read shows the old fact withdrawn or retired. The command exits 0 and writes one stderr
  line, `filed; older entry retired per read-back`.
- **Still active:** the command exits 1 with `filed, but older entries were not retired`, naming the fact, and says
  the outcome is unknown after a timeout.
- **Unknown:** a failed or incomplete read, a fact missing from it, or any other state. The command exits 1 with the
  same line, naming the outcome as unknown.
- The writer stops at the first retire it cannot settle.
- The "retirement that timed out is a tool fault" line from ADR 0216 now holds only when the read-back does not
  settle it.

## Why

- **A call's failure is not the outcome.** A retire can time out after MOOT has done it. Exiting 1 then reported a
  fault that did not exist, and invited a second retire of a fact already retired.
- **The read-back is evidence.** §28 step 1 says that missing evidence never counts as a pass. A complete timeline
  that shows the fact withdrawn is evidence present, so exit 0 is a pass on what was read, not a guess.
- **Only a complete read counts.** An incomplete read, or a fact missing from it, cannot show the fact gone, so it
  stays a fault, as ADR 0216 asked.
- **The failure stays visible.** The stderr line keeps the call's failure on record, so a flaky MOOT still shows.

## Options not taken

- **Always exit 1 on a failed call** (the old behaviour). It reports work MOOT did as undone.
- **Retry the retire.** A second retire of a retired fact is a write with no purpose; the read answers the question.

## Tests (runtime, landed)

- `tests/runtime/tests/unit/test_v55_decide_stores.py::test_moot_file_retire_readback`
- `tests/runtime/tests/unit/test_v55_decide_commands.py::test_commands_file_outcome`
