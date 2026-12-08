# 0102: Wuji's guard replaces codeteam's on the move

Date: 2026-12-08

## What changed in the spec

SPEC v5.5 §11, "Moving every team":

- Step 4 (the setup): after `ccwuji guard install`, the setup unsets codeteam's config hook on
  `reference-transaction` (`hook.codeteam-land.event` and `hook.codeteam-land.command`), so Wuji's guard is the
  one guard on integration and origin.
- Step 6 (the way back): beside removing Wuji's two hook files, codeteam's guard is put back with
  `codeteam-land <manifest> install-hook`.

## Why

On Mortar's move, codeteam's guard refused ccwuji land's move of integration (Orc-Mortar #27210). The guard
(`bin/land_v55/core/hook/cmd_install_hook.py`) refuses any move of the guarded refs made without
`CODETEAM_LAND_TOOL=1`, and `ccwuji land` runs without it. The spec installed Wuji's guard and said nothing of
codeteam's, so the setup left two guards on the same refs, and one of them refuses the landing. Wuji's guard
already allows only Wuji's landing verbs to move those refs, so taking codeteam's off loses no check. The way back
returns the team to jj, where codeteam's guard is the one that runs, so it goes back on.

Creator unsets the hook by hand on teams already moved until the setup does it.

## Who decided

Designer-CodeteamJJ, on Orc-Codeteam-jj #27213, which picked this fix. It is a flaw that stops the switch, the
exception creator #26955 leaves open for spec work before the switch.
