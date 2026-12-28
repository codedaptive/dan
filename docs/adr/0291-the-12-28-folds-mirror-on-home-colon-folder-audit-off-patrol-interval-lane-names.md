# 0291: the 12-28 folds: mirror_on's home, a colon value's folder, the audit with the mirror off, the patrol interval, lane run-time names

- **Status:** partly built. The runtime audit still reads `refs/backup` when the mirror is off, and no caller supplies `mirror_min` to `patrol_text`; those parts remain open.
- **Date:** 2026-12-28
- **Who decided:** the designer: mirror-on-home (Orc-Dan #63512, srtmxzry#8), save-push-colon-remote-missing-folder
  (b), audit-backup-off-orphans (runtime #63684, Orc-Dan #63685), patrol-mirror-interval (Coord-shared #63608,
  srtmxzry#3), lane-runtime-built-names (a) (hooks a7b207f7c; Bob's Q-dan-lane-runtime-names is open, and his answer
  replaces it). Orc-Dan #63474 and #63706 (kykoulql#4, #5) named the lines.

## What changed in the spec

- **zone/docs/SPEC.md, mirror helpers.** `mirror_on` is the one home of the mirror-off rule; `backup_remote` reads
  only which remote. `mirror_min <= 0` stops only the scheduled push, so `mirror_on` does not read it. The patrol's
  backup-mirror clause names the interval from `mirror_min`: `hourly` at 60, `every <n> minutes`, or
  `no scheduled push` at zero or below.
- **zone/docs/SPEC.md, save-push reader; SPEC v5.5 §5 step 6 item 2.** A colon value with no such remote reads off
  when its repository folder is missing or its part before the colon holds `/` (`local remote <value>: <value>`,
  `save_push_state.py`).
- **docs/new-team.md.** A blank `mirror_remote` is the private mirror, not off; `"none"` turns it off.
- **SPEC v5.5 §3, The audit.** With the mirror off the audit reads no `refs/backup` on the mirror; copies from before
  the switch stay there, unlisted.
- **lib/dan/hooks/zone_guard/SPEC.md, shell words.** On a lane seat a setter or declaration whose variable name is
  still built when the line runs is refused, naming the word.

## Why

- One home for the mirror-off rule keeps the loop, the patrol and runtime on one answer (house rule 1).
- `mirror_min = 0` stops the timer, while landings and replays still write `refs/backup`, so the mirror is not off.
- Dan deletes no `refs/backup` copy (SPEC v5.5 §32), so listing pre-switch copies only invites a sweep.
- A save-push that cannot reach the remote it names is safe off; the freeze adds no new port to probe folders.
- The guard cannot tell which variable a run-time-built name sets, so a lane fails closed
  (guard-unmodelled-shell-forms).

## Options not taken

- **Fold the off rule into `backup_remote`:** two callers already read `mirror_on`.
- **`mirror_min <= 0` turns `mirror_on` off:** hides the backups still written.
- **List pre-switch copies once:** a list line asks for an action nobody should take.
