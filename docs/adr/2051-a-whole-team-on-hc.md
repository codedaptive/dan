# 2051: a whole team on hc (step 5)

- **Status:** accepted.
- **Date:** 2026-12-26
- **Who decided:** the designer, writing the plan for M5, which Bob set through creator on 2026-12-26.

## What changed in the spec

- **herdr-core §15** is new: the plan for §6 step 5.
  - Each team has its own hc session, `dan-<product>`. A small `hc_core` port starts and stops its core, with a
    clean environment.
  - The loop runs in an hc terminal labelled `dan.seat` = `loop`. It counts as alive only when that terminal is live
    and its heartbeat is fresh.
  - `up`, `unhalt`, `down`, `halt` and `ensure-loop` no longer use the herdr server. `down`, `sleep` and `halt` wait
    by reading `get`.
  - Claude's exit dialog is read and answered through `Terminals.read` and `Terminals.keys` at the recorded address.
  - `halt` kills a seat still live after `--wait`.
  - A run the core lost is ended in the seat's record with reason `lost`.
  - After a reboot, `dan up --if-was-up --resume` brings the team back. A launchd agent that `ccdan init` writes runs
    it at login.
- **herdr-core §6 step 5** points to §15 and its Done.

## Why

- §8 item 4 asks for a reboot to bring a team back with one command. Step 4 left the team's start, stop, halt, the
  loop's terminal and the exit dialog on herdr (§13.2).
- The core passes its caller's environment to seats (§2, 2026-12-20). So the core is started with a clean
  environment, and one session per team keeps one team's seats away from another's.
- `/exit` with background work sends no event (§2, 2026-12-26). So the dialog can only be found by reading the
  screen a short time after the `/exit`.
- A halt that leaves seats running does not keep the team down. The kill after a wait was always step 5's
  (§11.3 piece 4).

## Options not taken

- **A `restart` command:** `down` then `up --resume` already does it, and `restart-when-safe` covers single seats.
- **Keeping `HC_SESSION` as the team's session:** one variable for every team would put two teams in one core.
- **Leaving the reboot return to the herdr plugin's hook:** the hook is herdr's, and step 9 deletes herdr.
