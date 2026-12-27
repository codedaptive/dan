# 2052: M5 team controls as built

Date: 2026-12-27. Decided by: the designer (Designer-Dan2x), on the orchestrator's requests from the M5 lanes.

## What changed in the spec

In SPEC-dan-2x-herdr-core.md:
- §2 records the step 5 halt seen once (loop, 2026-12-27): the digit alone confirms the exit dialog's row, hc sends a
  `turn` with state null at exit, and an interrupt at the dialog closes it like Esc.
- §13.1: a null-state `turn` at exit is a turn end with no outcome.
- §15.1: no caller chooses the team's session; every caller derives it through `team_session`.
- §15.2: a deck refresh starts the session reads before the team rows, under one shared 15-second deadline.
- §15.4: the command reads the screen at once and every 5 seconds after `/exit`; Enter or Esc follows the digit only
  when the dialog is still shown.
- §15.5: halt records its kill as a new answered stop with `stop_reason` `killed`.
- §15.7: two launchd agent files per team (login, and every minute); runtime's cron `ensure-loop` line retires;
  `ensure-loop` acts only when the team is up and neither down nor halted.
- §15.8: `down` ends the seats; the terminals fake models a core stop and `FakeHcCore` records ensure and stop.

## Why

Each line records what the M5 lanes built and what the halt observation showed, where the spec said otherwise or
nothing. launchd runs one program per agent file, so one file could not run both the login command and the minute
check; one file running `up --if-was-up` every minute would restart seats that ended on purpose (§15.6). The halted
refusal in `ensure-loop` keeps a halted team down, as §15.5 and M5 ask.

## Amendment 1 (2026-12-27)

§13.1: hc's null-state `turn` at a seat's exit is not a turn end and is skipped; it counts no turn, and the
`finished` event ends the seat (null-exit-turn, option a; Kong and shared). Counting it made a seat that exited before
its first turn look started. §15.7 adds that v1's wake stands aside on a v2 team (runtime zryvosox) and that at
cutover both launchd agents load before it does.
