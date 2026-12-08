# land_v55

The [land] v55 functions of bin/codeteam-land; the Host rule is in `__init__.py`'s docstring.

## Folders

Every jj call goes through share/codeteam_jj.py with the team's config file, written first, so jj never reads
or writes a user's own config (S-4 in team/settled.md; SPEC v5.5 §11; R-27: never `jj config set`). The jj-config
command writes that file and prints its path, with no jj call. The tool's internal cuts (revert, docs stamps,
migration) stay git worktrees through wo_cut_git, landed by the git landing; the seat commands below (join, zit,
squash, squash-withdraw, fold, absorb, show, approve, send-back, would-merge) do the request's and the zone's steps in jj, and
land-change and land-verdict land, publish and move the zones in jj.

A landing set (SPEC v5.5 §17) is for changes in several zones that compile only together. The set command names it
in SETS_FILE: its members, one work order in each of two or more zones, in the order they land, and each member
zone's last squash at naming ("squashed"); a zone is in one set at a time, and zone_set gives the set holding a zone, with the zone's partners (the set's other member zones). A
member's request folder is cut on a merge of its zone with each partner zone's newest commit, holding the partners'
paths too (wo_cut_folder), and its record names the set, the partners and the merge's parents (merge_parents,
set_member_keys), so the lead codes and runs G1 against the partners' changes while each of its commits holds only its
own diff. A request cut before its set was named, or whose set has gained a member or lost a partner since, takes
those keys from restamp_set_member, which set runs for each live request already cut in a member zone while the set is open (it ends, end_set, once every member has published: a squash its request joined into, or a
squash of its zone other than the one "squashed" names, so an older squash landing when the set was named does not
end it) and join runs before set_join:
merge_parents' first entry is the newest commit in the folder's ancestry that is in the zone's current history or the
cut's, usually the zone commit the request is based on (the cut's base when the folder is gone), then each partner's
commit the record already holds, else the partner zone's newest commit, and the folder's sparse set gains the
partners' paths. The folder is never moved then (§9 step 4); its next join puts it on the partner merge (exit 3).
Ending a set, or naming it again without some of its zones, takes those zones' live requests out of it, held ones
too, before the set file changes (release_set_folders). A request or @ already conflicted is not moved at all and
its record stays stamped, named on stdout. Otherwise the request's committed work first leaves the partner commits,
so a plain join never carries another zone's work: its empty partner merges are abandoned, its first commit is
rebased onto merge_parents' first entry's current commit (a rewrite may have hidden the recorded one), and each later
commit made on a partner merge onto its other parents, @ moving with them; when that leaves the request or @
conflicted, every commit is rebased back onto its original
parents, @ with them, giving back each tree, and the record stays stamped (as it does when the request has more than
one first commit), named on stdout with the advice to commit or resolve, then join. Then a folder whose @ is a partner merge has @ put on its first parent, the request's own side
(a new change when @ is empty, else @ rebased there with its edits), and the record loses v55_set, partners and
merge_parents; when the edits conflict off the partner merge, @ is rebased back onto its original parents, giving
back its tree, and the record stays stamped with the set's name (the set itself may already be gone), named on stdout
with the advice to commit the edits, then join.
Under [land] history = "ccwuji" no set is named: set refuses (exit 2), set --end refuses while a member zone has a live
request, and zone_set and set_join exit 2 for a set named before (landing sets on ccwuji come with wave B, after the switch).

folder-widen adds to a request folder the paths its checks and tests need that its cut left out; zone-tool runs it on
a request folder before a check or a test submit. With --check it writes nothing to the request folder or its record
(no widen, no record save) and answers by exit code: 0 nothing missing (also when the folder's sparse set holds ".", a whole-tree ccwuji folder), 1 paths missing (named on stdout), 2 an
argument refusal (the work order has no request folder, or PATH is not it), 3 it could not check (a jj failure, a bad
config or an OS error; on stderr), 5 a refusal while reading the target. The widen and the check compute the target
with the same helper, request_folder_target.

`drain-check [--json]` names each request folder not joined or withdrawn, each squash out, each landing in flight, each
landing set open and each zone whose branch is not at the base's commit and is either not descended from it or ahead of it by more than receipt-only changes (files under validation/jin/ or .jin/), or whose diff from the base git cannot read; read only (it makes no `land/` folder); exit 0
nothing open, 3 something open (SPEC v5.5 §11 step 2). In `cmd_drain_check.py` and `drain_items.py`.

## Seat commands

The request lead joins (SPEC v5.5 §5.2-5.3), runs `fold <zone> --wo <request>` when a conflicted join, resolved on
top, leaves older commits marked conflicted under a clean tip (cmd_fold, fold_commits; §9 step 3), and runs
`absorb <request>` for review fixes under history jj (cmd_absorb; §4 step 4); the zone coordinator runs
`fold <zone>` for a zone's conflicts once the lead that resolved them has joined (the not-moved REQUEST names it,
fold_hint; report_moved_zone sends it once per set of conflicted commits, recorded in v55-fold-sent.json), and runs the zone's ZITs (§6; a run
over the slow-tests limit is flagged, never held, with a follow-up for the zone's next squash: zit_slow_tests),
squashes (§7.1; a fold into its squash out moves the zone's idle request folders on that squash onto the new squash,
and waits while a lead is running in one, as the lane ledger says: rework_moving_folders, lead_running) and withdraws
a squash still out, with its reason (squash-withdraw); Kong reads, approves and trial-merges a
squash, or sends its findings back to the zone (§7.3-7.4); he cuts his fix folder with fix-folder, at the
change's current commit, holding the paths of the zone whose squash it is; would-merge merges the change's visible commit, not the commit ID
given. An approval is kept in
approvals/<commit_id>.json under the zone, the squash's identity across its commits (one squash out per zone, S-2):
approval_record finds the zone's newest approval not yet published (a publish marks published only the zone's
approval at the squash commit that was published, mark_approval_published, whatever approval_record found), or an approval written before by change ID only at its own commit; a send-back, a
withdraw and a G7 fail drop it (drop_approval). Each command resolves the change ID or commit it is given once;
land-change, approve, show, send-back and fix-folder then find the zone whose squash out is at that commit
(zone_at_commit). An approval holds at a later commit of the squash while
its diff is unchanged since (settled S-3) or, for one recorded with approve --with-fix (before the fold, at the commit
Kong reviewed, while his fix is its own change), while the interdiff from that commit is exactly the recorded fix
(kept_approval, over approval_record; land-change, approve and a zone move's keep_moved_approval, which
report_moved_zone calls, keep it this way); land-change holds the change until the fix is folded; anything else voids
it. Each command writes the team's jj config first (S-4) and gives its path to the library's jj calls (zit_lock takes
none). The library keys a zone's ZIT lock and its
S-2 squash record by the zone string it is given, so zit, squash and squash-withdraw, which name a zone, give it as its
bookmark zone/<zone>, as wo-cut records it; land-change keys
the squash out of the zone it finds from the change the same way, join passes the bookmark wo-cut
recorded, and the zone moves after a publish use zone/<zone>.
wo-cut records the zone commit as zone_boundary (= base); each join, set member's too, records it again as the zone commit
read under the ZIT lock, or keeps the recorded one where bin/land_v55/zone_boundary.py says to.
For a team that runs ccjin (jin.toml in its root files), join first puts the receipts the folder holds under
validation/jin/ into the request's commits (carry_receipts, S-92). Under history "jj" they are squashed into the
request's last commit (on a set member's partner merge too, which jj then rebases onto it), or made a receipts-only
commit of their own when the zone already holds the folder's one parent. Under history "ccwuji", when every path git's
status lists is under validation/jin/, they are saved with one `ccwuji save receipts` naming each path, and join brings
that commit with the request's commits. A folder with any other unsaved change is not saved and join refuses it as
uncommitted; a refused save fails the join.
Such a team's join keeps no exception for test records (SPEC-tatertot-stage5 §4 5.1): it does not untrack them, and a
root test record counts as uncommitted work, as it does for zit's remove_joined.
A lane's G1 and G3 run its `jin_checks.unit` ids (`ccjin run <ids>`, `ccjin status <ids>`). A lane without them runs
`--level unit <path>`. An owns lane without them is refused at render, naming the lane.
Its zit runs the zone's zone checks in place of the ZITs (ccjin_zit, ccjin_run_args, own_checks_scope, own_check_ids),
always as `ccjin run <id>...` (SPEC-tatertot-stage5 §1 "A folder zone's own checks", §2 G4): a lane whose manifest entry
has jin_checks runs its jin_checks.zone ids, whatever its path, and orc, which has no lane, runs the manifest's
orchestrator_jin_checks.zone ids (§1 "The orc zone"). A folder zone without jin_checks (path not ".", nested_zone_folders)
runs the ids of the level-zone checks in the jin.toml files at or under its path, leaving out the folders of the zones
nested in it. Any other zone at "." has no ids, so no check, since any path there selects every zone's checks. The run
makes no `ccjin status` call and passes no path. Only ccjin's exit 0 passes (Orc #20563, SPEC-tensile-2026-11-20.md).
A zone that selects no zone check (no ids, or a folder zone whose check files declare none) runs no ccjin, and G4
reads the zone's test files in the tested tree (zone_test_files: is_test_file with [land] test_globs, over the files
under a folder zone's path less its nested zones, or those an ids zone's owns entries match, orc's orchestrator_owns;
§2 G4, "Holds a test file"): none, and it prints "no zone tests" and passes unmoved; one or more, and it fails with
exit 8 in the G4 row, naming the first test file. It is a fail (could not start, 127) when a check file cannot
be read or parsed, or a folder lacks a root file or the lane's jin.toml (lane_jin_toml) that the repo has. A run that
exits neither 0 nor 1 also prints a `could not start` line, and ccjin's own exit is returned. (ccjin_has_checks, which
asks `ccjin status`, serves G7 and G9 only.) Before the ZIT lock, zit asks `ccjin status <id>... --json` for those checks' covers and widens the zone folder, for the run only, to the tip files they cover, narrowing it after; wo-cut puts into the request folder the files at the tips of the zone and its set partners that the zone's unit and zone checks cover (covered_check_files). After exit 0, still under the ZIT lock, it captures the receipts file set of validation/jin/ from the disk (receipt_files, receipts_file_set), puts
the folder on a new change at the zone's tip, replays the set (replay_receipts) and commits validation/jin/ alone
as `receipts: G4`, moving the zone bookmark to it (commit_receipts); a set member does so on its own zone, never
on the partner merge, and the merge change its checks ran on has validation/jin/ put back to its parents, so it holds no receipts. Any other path the run changed is listed, not committed. Each run writes one G4 row in
landed.log (zone, commit tested, ccjin's exit, receipts commit, left-out paths, and for a set member the merge the checks ran on). Its commit_trees values leave out
validation/jin/, so a partner's receipts commit does not count as a move at squash.
Under history "ccwuji" its zit runs: the tested zone tip and the left-out paths are read with git, and the receipts are
committed on the zone through commit_files (commit_receipts) with no jj call; a set member's zit exits 2 (landing sets on
ccwuji come with wave B, after the switch).
A set member's join (set_join, §5 steps 2-3, §17 step 3) moves the zone bookmark only after G1 passes on the request
merged with its partner zones. It first abandons each empty commit on a partner merge (a merge the lead committed,
which holds no change of its own), then rebases each commit made on a partner merge (a fix, or ccjin's receipts; the
request's first commit only when it holds nothing outside validation/jin/) onto its parents without the partner
commits, then, when the request's first commit is not on the zone's current commit, has shared's join rebase the
request from that commit onto the zone (`jj rebase -s`, which leaves the partners' commits where they are; `-b` would
carry them too), so no partner commit reaches the zone. A conflicted commit of the request on the zone, left by this
join or an earlier one, exits 2. After a clean rebase, or when the folder is not on a merge of the request's last
commit with each partner zone's newest commit (a partner zone that moved since counts as not; a folder whose
rebased commits hold only receipts under validation/jin/ counts as on it when each such commit sat on each partner's
current side), or when a partner zone's newest commit differs from the one G1 last ran with (merge_parents' entry for
it; a renamed file counts by its source and its target) in a path of the member zone's scope, even if jj already
rebased the folder onto it, it exits 3 and puts
the folder on that merge, where G1 runs; joined again with nothing new on that merge, it moves the zone bookmark to
the request's last commit and puts the folder on a new partner merge, which join then removes with the folder. When a jj rewrite has hidden the request's first commit (the one handed to shared's join), a partner's side or the
request's last commit since join read it (current_commits), join exits 1 naming the change, the commit read and its
current commit, before it rebases the request (first commit), moves the bookmark, makes the new merge or saves the
record; a set member's zit does the same for a zone commit it read
for its merge, before it makes the merge.
Parents are compared as a set of commits, so partner zones that sit on one commit count once, as they are one parent
of the merge.
The findings command, which is not a seat command, also lists the findings sent back, not approved since and not dropped
(sent_back_open, over the rounds sent_back_records reads from each record sent_back_record parses).

## Landing

land-change lands an approved squash on integration in the team's integration folder (SPEC v5.5 §8.1, G6) and
lists what it changed for Nagatha's checks, with the G7 commands (g7_commands, R-39): the check slot's step for
g7_owner_zones' zones joined with reach over the changed paths that are not documents (docs_only_suffixes; reach
runs only when such a path exists), else for reach, first (g7_check_step: one g7-check over the reached folders
(cmd_g7_check), which prints the folders its errors fall in and sends no message, a step per folder for a team with
no ZONE_CHECK_CMD; S-54), then the integration tests; when integration's recorded position is behind base's (a
refused publish, then origin moved again), land-change first puts integration on the visible commit of base's change
(integration_onto_base, reset_onto). A comment-only squash
(comment_only_squash, §8 step 5) is published by land-change at once, without G7 (under history ccwuji, only when the
whole diff from base to integration's tip is comment-only too; the publish then records comments-only); every
other landing waits in LANDING_FILE for land-verdict, which takes her verdict (§8.3, G7) after flagging a G7 run over
the slow-tests limit (g7_slow_tests, S-37): fail (fail_landing) puts integration back on base and sends the squash
back when it owns a failure (as below), and otherwise publishes it as a pass does under jj, or under history ccwuji leaves
it to the base run (off_path_failure, below); pass publishes the base
(§8.4, G8). On a team that runs ccjin, land-change and land_batch also record G6 on each landed squash: its "g6", ccjin's
`proven <commit> --json` answer for the squash commit (ccjin_proven): its exit and one entry per check (id, kind, level,
verdict, receipt id), or an "error" line when ccjin is not found or its answer cannot be read; the landing goes on
whatever it says. Its G7 step is ccjin's, in place of the zone-tool steps (ccjin_g7_steps): one `ccjin run --level
integration <selectors>` with ccjin 0.4.0 or later, else `ccjin run --level integration .`, whatever the lanes' form.
The selectors are the batch's changed files that exist in the tree, then the ids (`ccjin checks --json`) of the
integration checks whose covers match a file the batch deleted and of every integration check with no covers, which
runs on every batch; `.` when the checks answer cannot be read. With no selectors, or no check for them, it runs
nothing and prints `G7: no integration check covers this batch, nothing runs`; the waiting record's "g7_no_checks"
then lists the reached zones, else [].
On such a record land-verdict pass (under history ccwuji, a fail whose "g7_failures" names a failure too) first commits G7's receipts, with the G9 receipts held (below), on integration as one
`receipts: G7` commit (commit_g7_receipts, commit_receipts), records integration's new position for the next
land-change's guard; the commit and the held paths it took go on the record as "g7_receipts", and the held set stays until base has
moved onto that commit: publish_landing and publish_batch then drop it (drop_taken_receipts), but a refused publish, a
comment-only squash published at land-change and a publish with no such commit keep it; paths outside validation/jin/ that the run changed are listed, not committed,
and a G7 row in landed.log names the changes, the commit and those paths. G8 asks `ccjin proven` for integration's commit
before G8 reads the review again and moves base (integration_proven, outside the approvals lock), so it is the receipts commit when there is one, and keeps the answer as the
landing's "g8" (a batch asks once for all its members); the publish goes on whatever it says, and the published row
(published_row) carries "g6" and "g8". g7-run
(cmd_g7_run) runs the waiting landing's G7 steps through step_results instead of by hand, side by side, except on a
team that runs ccjin, where they run one after another in the record's order with the check slot's compile step first
(the compile step and `ccjin run` would race for cargo's package-cache lock, and ccjin would mark its waiting checks
hung); every step still runs (exit 3: a step failed): the stored ones, or on a team that runs ccjin at run time the steps worked out again (g7_steps) and
saved, with their "g7_no_checks" when the landing reaches paths, under the landing lock, so a landing that waited
across the move to ccjin runs ccjin (a record marked "g7_check_again" keeps its steps); once the steps end it saves the
names of the failed steps as the record's "g7_failed" and what each failed step failed, by check and test, as "g7_failures". A
publish tells the zones it reaches and moves every zone with a folder onto it (§9). It also moves the team's live
checkout (its manifest repo) onto base (jj new under history jj, or git checkout --detach under ccwuji or in a git-only checkout) when its working copy is clean; an unstaged
LFS file, smudged or holding the committed pointer itself, whose pointer the base keeps does not count and keeps
its content; then
restarts the codeteam2 loops running from it when it holds v2/bin/codeteam2 and the publish's diff touches loop code,
asks the landing, recheck and validation runners of its bin/codeteam-land to restart when the diff touches the landing
tool, and otherwise asks each such runner whose own teams/<team>.toml in that checkout the diff changed, and, in
codeteam's own checkout, requests the build queue's restart when the diff touches build-queue code
(each of these also on a first publish, with no old base, or when the diff or a program file cannot be read); a dirty checkout
stays put and gets one NOTE naming the dirty paths and, when they would have restarted, the restarts it owes
(move_live_checkout). After the zone moves (made once the landing lock is released, before the command returns: moves_after_lock), the publish
runs no clean of a zone folder: zone build output stays across a publish (SPEC-build-output-clean §2). A moved
zone's approval is re-recorded (rerecord_if_approved) under approvals_lock, which drop_approval also takes, and only
while the approval read before the move still stands; the landing lock is not taken. G8 holds approvals_lock from its
second review read (unapproved_members) until base has moved (the jj move, or the push under ccwuji) and runs nothing
else under it, so a send-back or withdraw lands either before that read or after the move.
land-change with no change, or
--all, lands a batch (§8): every approved squash out in approval order (batch_queue; a squash held with land-hold CHANGE
counts as unapproved until released, and queue lists it HELD), each landed by land_batch, the
landed ones waiting for one verdict (wait_for_verdict; a waiting record lists its members, landing_members).
Under history "ccwuji" the docs stamp is made in the landing before G7 (or before the publish when G7 is skipped) and
committed by commit-files (stamp_in_landing); a failure before its commit is logged as docs_stamp_error and the same rows
are owed to the next landing. Under history jj, before a landing, one squash or a batch, waits for G7, the [land.docs]
after step runs in the integration folder and its output stays in that folder's working copy, so G7 judges rebuilt generated docs while integration does not move
(rebuild_landed_docs); land-verdict restores those files (the whole working copy when the changed files could not be read) before it moves integration (drop_docs_rebuild), and none of
them is published. A batch
fail (fail_batch) puts integration back on base (reset_batch), sends each failing member (failing_members) back to its
zone, and lands the rest again (reland_rest) and publishes them at once, with no second G7 (under history ccwuji they wait for a full G7), unless a member went back and
g7-run recorded failed steps ("g7_failed") whose names start "compile ": the record then waits with only those steps
("g7", "g7_check_again", printed for Nagatha to run, g7-run running them) and land-verdict takes its verdict before G8.
The rerun is once only: a record already marked "g7_check_again" that fails again with a member going back publishes
the rest at once (_rechecked returns []). land-verdict pass on a "g7_check_again" record is refused, exit 5, with the
record left waiting, until g7-run has run its steps and recorded "g7_failed" == [] (_check_rerun).
A G7 failure, of a batch or of one squash, that names a missing item (missing_name) goes first to each member whose diff
removes a line holding the name (removed_name_members), whichever zone owns the failing file, placed or not
(placed_failures keeps it); any other goes to the member whose zone is the failing path's specific_owner (SPEC v5.5 §8
step 3); when the path has no specific owner, or its owner has no squash in the batch, it goes to the members whose changed lines lie on the
failing test's path (unowned_failure, the one place of Bob's V55-BATCH-1 rule, over function_ranges,
failing_test_callees and squash_hunks); when none does, nothing goes back for it and g7_fix_forward files it as a G7
finding for the failing test's fix_forward_owner, with one FIX-FORWARD REQUEST (finding-drop withdraws it), and files
nothing more while that finding is open (a failure naming no place and no removed item, split off by placed_failures, is filed the same
way to orc); a batch pass first reads each member's review again, under approvals_lock until base has moved (unapproved_members: withdrawn, or sent back at its commit and not approved at it since), and a member found so leaves with its set partners, the rest landing again from G6 and publishing on their own (exit 3 when none is left), else moves base once and publishes each member (publish_batch); a single pass (publish_landing) refuses, exit 3, a change so found, with base unmoved and integration back on base. That one move of base also
moves the team's live checkout (its manifest repo) onto base (jj new under history jj, or git checkout --detach under ccwuji or in a git-only checkout) when its working copy is clean; an unstaged
LFS file, smudged or holding the committed pointer itself, whose pointer the base keeps does not count and keeps
its content; restarts the codeteam2 loops running from it when it holds v2/bin/codeteam2 and the publish's diff
touches loop code, asks the runners of its bin/codeteam-land to restart when it touches the landing tool, and
otherwise asks each such runner whose own teams/<team>.toml in that checkout it changed, and, in
codeteam's own checkout, requests the build queue's restart when it touches build-queue code
(each of these also on a first publish, with no old base, or when the diff or a program file cannot be read),
and otherwise sends one NOTE naming the dirty paths and any restart owed; each member's own publish then leaves
it. One landing or batch waits at a time, and both commands hold the queue's lock; send-back and squash-withdraw take no landing lock (SPEC v5.5 §8 step 1) and wait at most for G8's approvals window (its second review read and the move of base), under which each refuses, exit 5, a change already on base. A zone's squash out is the
library's squash_out, asked in team.repo so no zone folder's working copy is snapshotted, and its current commit is zone_squash_commit's; the zone whose squash
out is at a commit is zone_at_commit's,
which land-change, approve, show, send-back and fix-folder share, and a G7 fail's relanding finds a member's zone by
its change (zone_for_squash, through member_set; a batch from the queue lands each member under the zone batch_queue
queued it from);
On a ccwuji team, `land-verdict fail` with no failure traced to a squash runs the failing checks on the base, from
ccjin's receipts where they answer, else after `ccwuji back-out` (base_run). If they fail there too, the landing
publishes with `g7-no-new-failure`. If one passes there, one squash or set at a time is left out until the failure
clears, and that squash goes back (off_path_failure). If none clears it, each member is land-held and orc is told. A
batch landed again less a member waits for a full G7. Under history ccwuji, a fail whose record's `g7_failures` is
missing or empty exits 2 before anything moves; the landing waits for g7-run and the verdict again. Under ccwuji a fail
with no owning squash goes to off_path_failure, not publish_landing.
land-change holds no ZIT lock and never waits for the zone's squash command (SPEC v5.5 §8 step 1): it reads the
squash's commit and the approval at it once, at G6, and lands exactly that commit: under the zone's landing-hold lock (landing_hold_lock) it writes the squash into LANDING_FILE, which then holds it until it publishes or leaves the landing, and reads its commit again before the merge (land_under_zit_lock). G6 reads the squash's commit again before
integration moves and again under the landing hold; a commit that moved is refused, exit 5, naming the change ID, the
approved commit and the current one. A zone's move takes the same lock for its re-read of LANDING_FILE and its rebase (move_zones_onto); G6 takes no other lock inside it (the approval check, which takes approvals_lock to re-record a kept approval, runs before it). approve, each time it saves an approval (a plain one, --with-fix, or a re-record at a moved
commit; one already at the current commit tells no one), sends the integration builder (the [[assistants]] entry whose
agent is integration-builder) one READY naming the zone, the change and the commit (ready_to_builder); a team with no
such entry is told nothing, and the approval stands.

Sets (SPEC v5.5 §17): batch_queue holds a set until every member's squash is approved (a held member's squash is not,
so a hold keeps its whole set out) and queues it whole in set order
at its latest approval's place, each member with its zone, so a member withdrawn after queueing still holds its set
(member_set); land_batch marks members "v55_set" and, on a member's conflict or skip, resets
integration to before the set's first member and drops the set from the waiting record; failing_members and fail_batch
send a G7-failed member's set partners back with it; land-change CHANGE refuses a set member (exit 2); zit runs a set
member's ZITs on the merge with its partners and records their commits, their trees and the zone's origin, and squash
waits for a zit pass at the partners' current trees and the zone's current origin (a partner's new commit with the same
tree, such as its own squash, counts as unmoved).

## Orc

Orc is a zone here too (SPEC v5.5 §2): its folder zwt/orc holds the whole repository, and the mail a zone's
coordinator gets (a conflicted or failed landing, conflicts after a move) goes to the orchestrator; a squash that
changed in a move goes to Kong unless its approval is kept (kept_approval), as for any zone. Under [land] v55 the git landing refuses an orc work order a person
cut; orc's work lands as zone orc.

## Guarded positions

jj runs no git hooks, so the reference-transaction hook cannot stop a jj move of integration or
base (S-1). Under [land] v55 the rule is that only this tool moves them, but jj still can: each move this tool makes is
recorded, and every landing first checks that the guarded refs are still where the record says, so a move by anything
else is caught at the next landing and stops the queue.

## Review after publish (§9 step 6, R-36)

A publish closes the open findings its squash named with squash --fixes and
the slow-tests follow-ups it named the same way (record_fixes keeps them in FIXES_FILE by change ID, close_fixes
closes them; a publish also retries the leftover entries of earlier published changes; squash-withdraw carries the
entry to the zone's next squash, drop_fixes) and asks the reviewers after publish (owners) to read the change
(ask_review; on a team that runs ccjin its request names the finding command's --receipt <id>|none); nothing waits for
them. On a team that runs ccjin, finding's --receipt <id>|none (finding_receipt) is stored as the finding's "receipt"
(null when not given) and a `Reason: code-wrong` finding without it is refused, exit 5; any other team's row has no
receipt key. Under [land] v55 finding, findings, reviewed and layers --change name a published change by its ID or a unique
prefix (published_change): change_finding files a finding on it and route_finding sends the fix to the zone's coordinator for the
zone's next squash (a security finding through security_fix_forward, which also tells the orchestrator when it is not
the coordinator: rule 12), except that a severity 3 code finding joins the zone's fix-forward for the day
(daily_fix_forward, fix_batch's record fix-forward/<zone>-<day>.json; only the finding that starts it sends a
REQUEST), and a comment finding joins the zone's docs-only work order (docs_fix_forward, fix_batch's record
fix-forward/docs-<zone>.json; only the finding that starts it sends a REQUEST, to the guard, who cuts it (wo-cut), fixes
it and joins it, for the coordinator's next squash to carry up with --fixes; when the guard filed it, the text goes to
stderr and no REQUEST is sent). finding-rekind changes an open finding's kind (rekind_finding), takes its id out of
every fix-forward record and routes it again with route_finding. Under v5.4, cmd_finding routes the guard's v54-backlog-<zone> findings the same way
(§9 step 7): a severity 3 code finding joins the day's record, and a comment finding joins the zone's docs-only work
order, which the guard cuts and lands (land --fixes). On both, any finding on a .md under docs/design/ or
rules/ (spec_doc) stays its own fix-forward for the file's owner.
A security finding a review left in a request folder's guard file is read (security_findings) before the folder is
removed, and a guard file that cannot be read keeps the folder. Once the folder is gone, or retired with the folder kept (folder-remove of a folder that is no jj workspace and holds more than generated caches and build output, generated_cache), each finding goes to the
orchestrator at once in one NOTE (raise_security_findings). A joined folder, including one an ended lead's cleanup
joins, also holds it in `<land dir>/security-held/<zone>.jsonl` before the folder is removed (hold_security_findings;
a removal that fails takes those lines back out), since its code lands with the zone's next squash; when that squash
publishes, publish_landing files each held finding on the change
(file_held_findings: findings/<change_id>.json, then security_fix_forward) and empties the record. A folder removed
without a join (wo-retire, folder-remove of an unjoined folder, the cleanup's abandon of a folder with no commit of
its own, and the v5.4 tree cleanup) has no publish to file its findings: they are raised only. A close or a withdraw
removes no request folder.
change_reviewed records a review in REVIEWED_FILE, and
change_layer_changes lists the layer violations the change added, with the [layers] order from the team manifest at
each commit (manifest_at; the disk copy for both when the manifest is outside the repo; a commit without the
manifest, in the repo, has no order).
record_tool_findings records the check slot's cctao findings (by cctao) in the findings files, each for its path's
fix_forward_owner, a security finding open and raised through security_fix_forward, any other error finding refused, a rule that covers nothing open as a
rule-file row, so findings-count counts them with the reviewers'. The
tool-check command (cmd_tool_check), the command a team's ZONE_CHECK_CMD can call for the check slot, runs cctao at the
git top (cctao_check_run), or, when [land] check_command is set, that argv with {base} replaced by tool_check_base's
commit and a leading ~ in each part expanded, at the top with no paths (check_command_run), and hands a report of exit
1, 4 or 6 to record_tool_findings under tool_check_key's key. The rule file is [land] check_rules (default tao.toml;
a leading ~ is expanded, else it is relative to the top), and cctao's --base is
tool_check_base's commit; with check_command, check_rules is only the rule file named in the record and on
covers_nothing lines. Before it runs, the [land] root_files the top lacks (missing_root_files, which zit_passes
shares) are printed, and under cctao a rule file missing at the top means the check could not run. The findings
command's listing helpers (findings_key, filtered_findings, print_findings, finding_line) serve v5.4 and v5.5
alike: bind runs for every team, and findings_key resolves a published change only under [land] v55. findings-count
(cmd_findings_count, finding_counts) counts every finding and sent-back round by kind, Reason: and raiser, and on a team that runs ccjin the findings rows by receipt
("id", "none" or "(not given)"), under either, and writes nothing.

## Bisect (§10.4)

When the base's tip fails validation with tests no open finding holds and squashes published since
the last pass went untested, bisect_blame searches them with validation runs logged to BISECT_FILE and names the zone
the new findings go to.
It searches each row's own land commit (`landed`), so a batch splits by member; members it can't split are all named.

## Validation finding owner

A failing validation test with no other owner goes to the zone the team's test
owner map names (mapped_test_owner), else to the zone owning its path (path_owner); a tie goes to the orchestrator.

A G7 failure's member rests first on a path's specific owner (specific_owner): the zone whose longest owned entry
holding the path is not the whole repo ("." or ""), none when zones tie at that length (a tied path has no owner for
blame, but reach runs every tied zone's tests) or only whole-repo entries hold it.
The zone a fix-forward or tool finding goes to is fix_forward_owner's: the one zone whose longest entry holds the path,
the orchestrator when none does or when zones tie at that length (a tied path has no fix-forward owner). The test owner
map's zone for a path (path_test_owner, asked with the file stem, or the path as given when the stem has a ".") is
used by G7's owners (g7_owner_zones), not by fix_forward_owner.

## Validation on a ccjin team (G9)

validate_one runs a ccjin team's validation through ccjin_validate. A remote tier runs the tier's own suite there
(check_at with disk_check, as for a team without ccjin) and keeps no receipts, since ccjin's receipts are read off the
clone's disk. On a local tier ccjin runs, never the tier's suite: land-check only checks the toolchain fingerprint (a mismatch is a toolchain row) and
then checks the clone out at the commit (suite ":"); ccjin_validation_runs then runs `ccjin run --level integration`
and `ccjin run --level validation` there, each when `ccjin status --level <level> --json` lists a check or a problem
(SPEC-tatertot-stage5 §2 G9): receipts answer unchanged checks, the fresh, stale, failed or disputed ones run, and no
check at any other level runs. Each run has the team env of its own level's test group (CODETEAM_TEST_GROUP=integration
or =validation). The row carries both exits under "ccjin" ("no checks" for a level not run), and any exit
other than 0 fails it; a status answer that cannot be read makes the row an error, with nothing run and nothing
held. The clone's validation/jin/ against
the tested commit's tree (tree_receipts, receipts_file_set) is held outside the integration folder (hold_receipts, in
held_receipts_file under the team's land dir, base64) until the next G7 receipts commit takes it (held_receipts).

## Validation load failures

SPEC v5.5 Stage 7 steps 1, 4, 5 (creator #7311), v5.4 and v5.5 alike. validate_one sorts a failed run's tests
(sort_failures) by history (load_history, changed_since, touches_test) and one rerun alone (rerun_alone) into load
failures, logged with the load average (load_average) to LOAD_FAILURES_FILE (load_log_rows, append_load_log) and never
filed, the third asking the test's zone once for a fix (load_fix_request), and real ones, filed as before, while a
commit with no product or validation-test change since the last pass gets a skip row instead of a run
(unchanged_since_pass, skip_validation).
