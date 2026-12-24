# 0167: every team has a Director

- **Status:** accepted, not built. Orc-Dan cuts the orders to build it; runtime's `director-seat` (#36196) is the first.
- **Date:** 2026-12-18
- **Who decided:** Bob decided it on 2026-12-18 at 10:5x, through creator #36193 and #36194, marked required: "Directors
  for every team." He accepted the dan-2x pilot. The designer made the calls listed below.

## What changed in the spec
- **New: SPEC v5.5 §27, "Every team has a Director".** It covers:
  - the seat: the `[[assistants]]` entry with agent `director`, its name, its model and its role;
  - the seat's home, which `codeteam2` now makes for any seat whose home is missing;
  - what the Director does, which is the pilot's role, except that it now forwards operator asks to creator;
  - what its tools allow and refuse;
  - who messages it;
  - the timed wake, set by `timed_wake_min`;
  - when the work is done.

## Why
- **Bob asked for four things:**
  1. a Director seat in every manifest;
  2. the pilot's two gaps closed: `codeteam2` makes a new seat's home, and the seat's tools enforce the read-only
     limit;
  3. the 30-minute check for stuck work, sent as a timed wake on every team;
  4. the orchestrator and the designer told to message their Director.
- **The loop sends the timed wake.** Bob allowed either the loop or launchd, and Orc-Dan chose the loop (#36196). The
  design is the same as Dan 2.x's §12.2 (ADR 2006): one setting, `timed_wake_min`. So a manifest needs no change when
  2.x takes over, and no team needs a launchd job installed or removed.
- **The Director is found by its agent, not by a `[seats]` key, as on 2.x.** Both versions then read a manifest the
  same way.

## Calls made here that Bob may revisit
- **MOOT facts.** Creator's summary gave the seat MOOT reads and its journal. The pilot also files its own `director
  status`, `director watch` and `delivered` facts, and Bob asked for status lines "as in the pilot". So the tools let
  it file and retire facts, and refuse every other MOOT write.
- **`codeteam-question`.** Creator's list names reads, MOOT and `say`. The pilot puts a stall that is still the same at
  its next check to Bob through `codeteam-question`, and Bob accepted the pilot. So the tools allow it.

## Not decided here (next review)
- Whether `agents-bundle/` ships the Director. §24 step 2's tables do not list it.
- How a Director works on a team without the memory plugin (§24 step 1). The pilot's memory is MOOT only.

## Not changed
- **The charter.** The Director changes nothing and reports to Bob, so the floor and the workshop stay as the charter
  divides them.
- **Dan 2.x's tab grouping** (SPEC-dan-2x-herdr-core §12.1). It applies when 2.x takes over.
