# 2061: Loop parity gaps against 1.x

Date: 2026-12-27. Decided by: the designer, on land's loop parity inventory (Orc #15104), under Bob's priority on
operational replacement (creator #15041).

## What changed

herdr-core gains §15.10. It names four gaps that close:
- stop, halt and down act on a seat's terminal only after its labels confirm the team and seat;
- `ccdan init` carries 1.x's `ledger/reports/handoff.md` into the 2.x handoff store at cutover;
- `restart-when-safe` keeps the one-hour deadline;
- patrol keeps 1.x's waiting-review REQUESTs and its refusal, rebase, age and parked lines.

It also names the gaps that stand, and why: the Herdr view (step 6, with Bob), the backup push (ADR 2045), the disk
alarm (rules), the reboot path (15.7), MootPush, and display-only lines.

## Why

A replacement must not do less than 1.x where 1.x protected work or people:
- a kill by a recorded address alone could end the wrong process;
- seats that lose their handoff start cold;
- a seat that is never idle never restarts;
- reviews that wait without a reminder stall landings.

Everything else that differs is a deliberate change already recorded, or display only.

## Amendment 1 (2026-12-27, runtime parity inventory, Orc #15142)

§15.10 adds runtime's half:
- at cutover, `ccdan init` regenerates every launch line, so the status line gets the team folder as its positional argument and the
  old `questions.md` argument is gone (no compatibility form, ADR 2029); open questions need no carrying, since 2.x
  keeps them in the same `team/questions.md` (corrected from the code, Orc #15187);
- the missing `ccdan` binary stands until the candidate release (step 10), since teams run on `codeteam` and
  `codeteam2`.

## Amendment 2 (2026-12-28, loop via Orc-Dan2x #15480)

§15.10 item 1 counted a gone terminal as an unknown owner. Nothing clears a seat's recorded address on a clean exit,
so once herdr removed the pane every down, sleep and halt named that seat, and halt exited 1 with nothing running.
A gone terminal is now "not running"; only a live terminal labelled for another seat or team is an unknown owner.
This is 1.x's behaviour, which named only a live foreign process. Decided by the designer on loop's pick and Orc's
recommendation.

## Amendment 3 (2026-12-28, Bob via creator #15724)

Item 2, the handoff carry, is decided and becomes part of the build (ADR 2029 amendment 1). Item 6, the Herdr view, is
step 6 and a switch criterion (ADR 2067). Item 11's candidate release is a switch criterion; the `ccdan` name on its
own is not.
