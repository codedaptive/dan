# 0280: a local heads_remote has one reading, git mode counts in the unique-file compare, the ended sweep records every failed tool-check

- **Status:** accepted. Item 1 settles three readers that disagree (land fix-forward). Items 2 and 3 describe land's
  Chose lines (ff-vmn-differing-mode; ended-skip-unchanged, with ended-forget-environment narrowed to it).
- **Date:** 2026-12-26
- **Who decided:** the designer, on Orc-Dan #56298 (land #56294).

## What changed in the spec

1. **SPEC v5.5 §5, "No remote".** A `heads_remote` that is a local path or `file://` means no checkpoint remote, for
   every reader. `zone_push.py:42` writes `zone-push-no-remote` and does not exit 7, since exit 7 belongs only to a
   missing remote. `save_push_remote.py:19` already reads it as `none`. `evidence.py` reports "no checkpoint remote"
   and does not compare against it.
2. **zone/docs/SPEC.md, folder-remove.** A gitless folder's file is unique when its git mode or its content differs
   from the request tip. Landing runs on macOS and Linux only, so no Windows proof is owed (rule 18).
3. **zone/docs/SPEC.md, finish_ended_folders.** Every nonzero tool-check exit is recorded as `known_failure`.

## Why

1. §32 step 2 already says a local path is not a checkpoint remote, and the sorting in §5 sends it to
   `zone-push-no-remote`. The exit-7 reading turned a setup choice into a fault.
2. A mode change is real work. Losing an executable bit or a symlink would be a silent loss.
3. Recording only some exits brought back the repeated checks of creator #47821. A check runs again only when its
   files change (charter always-true 7).
