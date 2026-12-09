"""The names of the [land] v55 files in the team's land/ folder and of the integration folder, and the drain-check verb."""
# Under [land] v55, files in the team's land/ folder: the recorded tips of integration and base, and the stop marker.
POSITIONS_FILE = "v55-positions.json"
STOPPED_FILE = "v55-stopped.json"
# The landing that waits for its verdict, the log of published squashes, and the zones whose move after a publish was
# put off, refused for conflicts, failed or raised; the integration folder sits in the team folder (SPEC v5.5 §3).
LANDING_FILE = "v55-landing.json"
PUBLISHED_FILE = "v55-published.jsonl"
MOVES_FILE = "v55-moves.json"
# One row per docs stamp, at G8 or in the landing under ccwuji (SPEC v5.5 §8 step 4): {time, name, commit (null when
# nothing was stamped), made_by, covers: [change_id, ...]}.
STAMPS_FILE = "v55-stamps.jsonl"
# The prefix of a MOVES_FILE value whose zone was published and has not moved since: "published: <value>". ccwuji moves
# such a zone only when it is named as the published zone, never as a --move.
PUBLISHED_MARK = "published: "
# The review after publish (§9 step 6, R-36): the findings each squash out fixes, {change_id: [finding id, ...]}, closed
# when that change publishes; and one row per review done, {time, change_id, by}.
FIXES_FILE = "v55-fixes.json"
REVIEWED_FILE = "v55-reviewed.jsonl"
# One row per validation run of a §10.4 bisect; those runs never go into validation-results.jsonl, so the commit last
# validated stays the failed one.
BISECT_FILE = "v55-bisect.jsonl"
# The landing sets (§17 step 1): {name: {"members": [{"zone", "wo"}, ...] in landing order, "named", "squashed"
# ({zone: the change ID of its last squash at naming}), "g4"}}, written by the set command and cmd_zit's G4 record,
# read through zone_set and set_published.
SETS_FILE = "v55-sets.json"
# The squashes held out of a batch on purpose (land-hold CHANGE): {change_id: {"zone", "by", "at", "because"}}. Keyed by
# change ID, so a hold outlives an approval re-recorded (save_approval deletes the old approval file), a rework and a
# move of the squash.
HOLDS_FILE = "v55-holds.json"
# In the team's land/ folder under v5.4 and v5.5: one line per load failure, real failure, fix request, run counted as
# passed and skipped run of validation (SPEC v5.5 Stage 7 steps 1, 4, 5, creator #7311).
LOAD_FAILURES_FILE = "load-failures.jsonl"
INTEGRATION_FOLDER = "jj-integration"
# ccjin's receipt files: validation/jin/ and its store .jin/ (SPEC-tatertot-stage5 §5, §2 G1; SPEC v5.5 §11, "A
# conflict only on receipt files"); root: names each folder at the repo root. A jj fileset, parenthesised so a reader's
# ~RECEIPTS and files(~RECEIPTS) take the complement of both folders.
RECEIPTS = '(root:"validation/jin" | root:".jin")'
# The same fileset share/codeteam_jj_move_refusal.py reads: a path with a segment starting .jjconflict- is jj's
# conflict, materialised and committed as ordinary files, so a tip holding one is not clean. A tuple of jj filesets.
CONFLICT_FILES = ('root-glob:"**/.jjconflict-*" | root-glob:"**/.jjconflict-*/**"',)
# The verb that names what still holds a team from its quiet point (SPEC v5.5 §11 step 2).
DRAIN_CHECK = "drain-check"
