# 0287: Shared's path defaults, creator's inbox and the save-push cause

- **Status:** built in shared's squash lxpwvsvx (metrics-dir-default, b25ae24ae); this records it.
- **Date:** 2026-12-28
- **Who decided:** the designer (decision statusline-metrics-dir, from Coord-runtime #63093), on shared's built
  code; the install root's default is creator's (#62139). Closes findings lxpwvsvx #4, #5, #6, #8, #9, #14 and
  #15, hooks uzwvopxq #87, deck rvsmvqkk #2 and runtime rusrtlnq #1 and #2.

## What changed in the spec (zone/docs/SPEC.md)

- `statusline_metrics_dir(home, environ=None, named_user=None)`: `CLAUDE_METRICS_DIR` when set (with `~` expanded),
  else `~/.local/state/ccdan/statusline`. It was `metrics_dir(home)/control/gauntlet/statusline`.
- `creator_inbox(home)` is promised: `~/.local/state/ccdan/creator-inbox.log`.
- The state section names those two as the only Dan-wide files outside the state root.
- `install_root(env, expand)` is promised: `CODETEAM_INSTALL_ROOT`, else `~/devlop/team-dan/design/dan`.
- `runtime_settings` takes `checkpoint_cause`; a `local remote` cause keeps save-push off with that reason.
- The moves record's `error` names the prefix it carries when reading a squash out fails.
- **Amendment 1 (2026-12-28, Orc-Dan #63123; closes lxpwvsvx #2):** the save-push reader names its answer with no
  checkpoint remote (`local_only`, `heads_remote = "none"`, none configured): off, reason `no remote`.
- **Amendment 2 (2026-12-28, Orc-Dan #63258, Coord-shared #63239):** `checkpoint_url_key` and
  `dan.wujiflow.checkpoint_url` are no longer promised. `save_push_answer` judges a configured remote by its URL for
  every `heads_remote` form (shared 84183931f, lxpwvsvx #1 #3 #16), so they had no production caller left, and a key
  that was `None` for a colon name contradicted that. Shared deletes them and their test.

## Why

- The statusline metrics and creator's inbox are shared by every team and by seats outside a team (hooks' capture
  script, creator), so a team's state root is the wrong home; one Dan-wide folder serves them all.
- `CLAUDE_METRICS_DIR` lets a session point the statusline elsewhere, as hooks' capture script already does; one
  reader in `dan.paths` keeps hooks and runtime on the same answer (house design rule 1).
- The install root moved with the team's checkout (creator #62139).
- Without the cause, a local checkpoint remote read as "no remote", hiding why save-push was off.
- The prefix names the zone and squash a failed read was about; the bare `JjError` text did not.

## Options not taken

- **Move shared's reader back to the old spec path:** splits hooks' capture script from Dan's reader, or moves
  every session's metrics into one team's state root.
