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
