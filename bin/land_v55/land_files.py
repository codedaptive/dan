"""The names of the [land] v55 files in the team's land/ folder and of the integration folder, the drain-check verb,
and the results of a validation run that did not finish."""
# Under [land] v55, files in the team's land/ folder: the recorded tips of integration and base, and the stop marker.
POSITIONS_FILE = "v55-positions.json"
STOPPED_FILE = "v55-stopped.json"
# The landing that waits for its verdict, the log of published squashes, and the zones whose move after a publish was
# put off, refused for conflicts, failed or raised; the integration folder sits in the team folder (SPEC v5.5 §3).
LANDING_FILE = "v55-landing.json"
PUBLISHED_FILE = "v55-published.jsonl"
MOVES_FILE = "v55-moves.json"
# The G7 failures still owed (SPEC v5.5 §11): placeless ones to orc, and in case 1 the unowned ones against their path,
# [{"landing": the landing's record, "failures": [...]}] oldest first. owe_failures puts them here, each once: the
# verdict's placeless ones as fail_landing or fail_batch starts, a landing's carried "g7_placeless" (at reset_landing,
# before a publish removes LANDING_FILE, or at the verdict) and the unowned ones before they are filed; and
# off_path_fix_forward removes each once filed, so a filing that raises leaves it and the rest for its next call,
# whichever landing that is for.
OWED_FILE = "v55-placeless-owed.json"
# One row per docs stamp, at G8 or in the landing (SPEC v5.5 §8 step 4): {time, name, commit (null when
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
# read by zone_set, cmd_set, drain_items, publish_landing and, for the landing, landing_set.
SETS_FILE = "v55-sets.json"
# The squashes held out of a batch on purpose (land-hold CHANGE): {change_id: {"zone", "by", "at", "because"}}. Keyed by
# change ID, so a hold outlives an approval re-recorded (save_approval deletes the old approval file), a rework and a
# move of the squash.
HOLDS_FILE = "v55-holds.json"
# In the team's land/ folder under v5.4 and v5.5: one line per load failure, real failure, fix request, run counted as
# passed and skipped run of validation (SPEC v5.5 Stage 7 steps 1, 4, 5, creator #7311).
LOAD_FAILURES_FILE = "load-failures.jsonl"
INTEGRATION_FOLDER = "jj-integration"
# The verb that names what still holds a team from its quiet point (SPEC v5.5 §11 step 2).
DRAIN_CHECK = "drain-check"
# Results of a validation run that did not finish (SPEC v5.5 §10 step 4): never evidence for or against a commit.
UNFINISHED = ("broken", "unproven")
