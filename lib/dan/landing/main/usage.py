"""codeteam-land: check and review work orders, land them, validate and promote.

A zone receives other zones' work through integration. Current unit records satisfy the zone unit check;
non-docs-only sets compile and run repo unit tests in the first work order tree before Stage 3 review; queue-run runs
their integration tests once for each batch of ready entries. The runner lands one reviewed entry at a time, merging its members in order before moving
landing once. Stage 7 copies the proven base to integration. Under [land] v55 an approved squash lands on integration
in the team's integration folder, Nagatha's verdict publishes it to base or sends it back to its zone (a
comment-only squash is published with no verdict), every zone then moves onto the new base, and validation tests the
base's tip with no Stage 7. A team whose manifest names validate (a top-level `validate = "<command>"`) gets no
validation run and no G9: quick validation gates candidate to main instead. When a checkout of codeteam's tools is promoted (this one,
or a fork other teams run), Stage 7 restarts the loops and requests exits between whole stage jobs from the runners that
run its changed programs, wherever their manifests live. A pending build-queue restart is done at once by the next
runner tick that sees it, since the build queue's runner adopts running jobs (D584); it restarts the installed launchd
agents that run this checkout's build queue on the queue's folder, not a fixed label.

  codeteam-land MANIFEST wo-cut ZONE WO          a work order tree from integration's tip (git; warm build clone)
               [--paths P ...]               under [land] v55: a request folder from the zone's folder instead,
                                             holding P plus the zone's owned test paths (its owns entries with a
                                             `tests` path part), the zone's deps' paths, [land] root_files, the
                                             conftest.py files above them (default: the zone folder's paths; orc:
                                             the whole tree)
               [--goal G] [--done D]         under [land] v55: kept as given in the request's record (both needed
                                             unless --staff-as-orc or its live record, or with none its retired
                                             one, holds both; the git form ignores them)
               [--with ZONE|ZONE/REQUEST ...]  under [land] v55: on a merge of the zone's tip with each partner's
                                             side; exit 3, making nothing, when a partner conflicts
  codeteam-land MANIFEST set NAME ZONE:WO ZONE:WO ... | set NAME --end   [land] v55: name a landing set (at least
                                             two members in distinct zones, each in no other set; exit 2
                                             otherwise); a member's cut with --with also takes every other member;
                                             --end ends it, releasing its zones' requests, held ones too, from
                                             their partners (already ended is a success; exit 2: members given;
                                             exit 3 when a release conflicts: that request keeps its partners,
                                             the set still ends)
  codeteam-land MANIFEST folder-remove WO [--force] [--drop --reason TEXT]   [land] v55: remove a request folder
                                             and retire its record; --drop removes a folder whose work never
                                             joined, keeping its tip under refs/wuji/dropped; --force without
                                             --drop first saves unsaved work to <land dir>/discarded/<WO>-<time>.diff
                                             and prints its path, then discards it and removes the folder; a folder
                                             with unsaved work whose HEAD is not in zone/<zone> is refused first
                                             (exit 1, nothing saved or discarded): --force --drop --reason saves
                                             it and removes it (exit 8: removed, but its make clean failed)
  codeteam-land MANIFEST fix-folder CHANGE   [land] v55: Kong's fix folder on the change's current commit
  codeteam-land MANIFEST folder-widen WO [PATH...] --tree FOLDER [--check]   [land] v55
                                             Add the given repo-relative paths with ccwuji need, or widen to
                                             the record's target when none are given. Quiet for a non-v55 team
                                             or a WO with no record. Exit 2 for a missing or mismatched request
                                             folder, an invalid path or a path absent from the folder's HEAD.
                                             --check writes nothing. It reports pending files and stale paths
                                             only as reported by Ting, without changing the exit code:
                                             0 when nothing is missing (`<WO>: nothing missing: checked N paths`),
                                             1 when paths are missing (`<WO>: paths missing: a, b`), 2 as above,
                                             3 when it could not check, 5 a refusal while reading the target.
  codeteam-land MANIFEST zone-moves             [land] v55: move every zone onto the base after it moved outside
                                             a publish (a hotfix); creator, orc or the orchestrator only (exit 5
                                             otherwise); prints zone-moves: zone/<zone>: <decision> per zone;
                                             no landing lock
  codeteam-land MANIFEST drain-check [--json]   [land] v55: name what still holds the team from its quiet point (SPEC v5.5 §11 step 2); read only; exit 0 nothing open, 3 something open
  codeteam-land MANIFEST join WO                 [land] v55: put the request folder's last commit on its zone
                                             (exit 3: rebased onto the moved zone, or refused with nothing
                                             moved: a member down its set chain is stale or a set member's
                                             pin cannot be read; 2: conflicted, or its zone paused, or the
                                             request or its zone is in a landing set;
                                             4: joined, but the zone folder's sync failed; 7: not joined,
                                             its checkpoint was not pushed); the folder stays until the
                                             request closes, at the zone's next passing zit
  codeteam-land MANIFEST zit ZONE [--fresh]     [land] v55: the zone's integration tests under its ZIT lock
                                             (exit 2: a landing set holds the zone); --fresh: every check whose
                                             last receipt is not proven runs fresh; a proven receipt answers;
                                             a pass on the zone alone then does zone-push's work (exits 6, 7)
  codeteam-land MANIFEST zone-push ZONE         [land] v55: push the zone's tip to zone/<line>/<zone> on the
                                             checkpoint remote, or to zone-replay/<line>/<zone>/<base> when that is
                                             no fast-forward, or to zone-replay/<line>/<zone>/<base>-<tip> when
                                             that is none either, read it back, then close every joined request it
                                             holds and remove its folder; runs no test, and pushes nothing when the
                                             manifest has local_only or heads_remote "none" (exit 3: no zit pass
                                             stands on the tip; 6: closed, but a folder was kept (folder-remove
                                             removes it); 7: not pushed or not read back, nothing closed)
  codeteam-land MANIFEST docs-close             [land] v55: read base back from the checkpoint remote, then close
                                             every docs-* request whose approved docs commit base holds and
                                             remove its folder; a publish does the same; does not push base
                                             (exit 0: all closed, or none open; 6: a folder was kept, named with
                                             its reason; 7: base not read back, nothing closed)
  codeteam-land MANIFEST squash ZONE [--fixes ID ...] [-m MESSAGE]   [land] v55: squash the zone onto base, or
                                             remake its squash still out from the zone's tip (exit 1: ccwuji
                                             refused it; 2: conflicted, naming its files, or its zone paused,
                                             naming the paused folder and its files);
                                             -m names the first squash, or on a rework replaces its
                                             description; the squash's message carries its members' Doc-Level lines
                                             for the documents it changes, one per document at its highest level (a
                                             rework without -m adds none); --fixes: the open findings and
                                             slow-tests follow-ups it fixes, closed when it publishes (exit 1: not
                                             an open finding or follow-up)
  codeteam-land MANIFEST squash-withdraw ZONE --reason TEXT   [land] v55: take the zone's squash out of
                                             review, retiring its change ID while its work stays on the zone (exit 2:
                                             a blank --reason; 3: the zone's ZIT lock held)
  codeteam-land MANIFEST show CHANGE [--since-approval]   [land] v55: the change's diff, or only what changed
                                             since Kong's last review (approved or sent back)
  codeteam-land MANIFEST approve CHANGE [COMMIT] [--with-fix REQUEST]   [land] v55: record the approval of
                                             CHANGE at COMMIT; with --with-fix, REQUEST is Kong's fix request on top
                                             of the reviewed squash, recorded before it is folded, and land-change
                                             holds CHANGE until it is; without COMMIT, re-record it when nothing
                                             changed since, or only the recorded fix (exit 3: changed)
  codeteam-land MANIFEST fold ZONE --fix REQUEST   [land] v55: join Kong's fix request to the zone, fold it into
                                             the zone's squash (same change ID, new commit), remove its folder and
                                             re-record its approval at the new commit, or ask Kong again when the
                                             fold carried more than the recorded fix (exit 2: the join conflicted,
                                             or its zone paused; 3: a running landing holds the zone, or the zone
                                             moved again; 4: folded, but the zone folder sync after the join
                                             failed; 5: no such zone or fix folder, or unsaved changes in it)
  codeteam-land MANIFEST send-back CHANGE COMMIT --finding WHERE SEVERITY WHAT ...   [land] v55: send Kong's
                                             findings on CHANGE at COMMIT back to its zone and remove its approval;
                                             not for a security finding: under rule 12 it is filed after publish
                                             with `finding <change> --kind security` and holds nothing
  codeteam-land MANIFEST sent-back-drop CHANGE --reason WHY   [land] v55: drop CHANGE's latest sent-back round,
                                             filed in error, so findings --open stops listing it; logs who and why,
                                             and keeps the round, so the approval send-back removed is still owed
  codeteam-land MANIFEST would-merge CHANGE      [land] v55: try CHANGE onto integration and report its conflicts
                                             (exit 2: conflicted); a landing set member's squash is tried with its
                                             partners' squashes, in set order
  codeteam-land MANIFEST land-change [CHANGE] [--all]   [land] v55: land the approved CHANGE on integration and list
                                             what it changes; a comment-only squash is then published at once, with no
                                             verdict (exit 2: conflicted, back to its zone; 3: changed since approved
                                             or a publish refused). No CHANGE, or --all:
                                             land every approved squash, in approval order, as one batch for one
                                             verdict (exit 2: none landed, one conflicted; 3: none landed).
                                             A landing set lands whole, in its order: naming one member lands the
                                             set, or refuses (exit 5) naming the member not approved or held
  codeteam-land MANIFEST land-verdict [CHANGE] pass|fail [--failure TEXT ...]   [land] v55: the verdict on what
                                             waits (CHANGE, when given, must be one of the changes waiting): fail
                                             resets integration and sends each failing squash back to its zone (the
                                             rest of the batch lands again); pass publishes to base and moves every zone onto it
                                             (exit 3: publish refused); a comment-only squash
                                             needs no verdict
  codeteam-land MANIFEST g7-run [--step STEP]    [land] v55: run the waiting landing's G7 steps side by side
                                             through the build queue (exit 3: a step failed).
                                             --step reruns one step on the staged tip and saves its result
                                             beside the others. A ccjin (jin 2) team refuses --step.
  codeteam-land MANIFEST back-out [--hold CHANGE --because TEXT ...]   [land] v55: take every member off the
                                             landing in flight and put integration back on its base, holding
                                             each --hold squash as land-hold does, after the reset; approvals stand.
                                             A stale or untested batch's live G7 is stopped first
                                             (exit 5, nothing moved: no landing in flight, G7 started on a current
                                             tested batch, a G7 run that did not exit, or a --hold that is unknown
                                             or no zone's squash out)
  codeteam-land MANIFEST wo-pull WO [--landing]  merge integration (or landing, with --landing) into the work
                                             order tree (exit 2: conflict)
  codeteam-land MANIFEST land WO [--with WO2 ...] [--feature F] [--fixes ID ...]   check against integration, then
                                             queue the tested set; --fixes is the whole list of open findings and
                                             slow-tests follow-ups the landing closes, replacing an earlier land's;
                                             a land without --fixes keeps the list
  codeteam-land MANIFEST queue [--waiting-on NAME]   the queue in take order; each line ends with what the entry
                                             waits for and since when, where its record says; --waiting-on lists
                                             the entries waiting on that reviewer, oldest first
  codeteam-land MANIFEST wo-hold [WO --because WHY | WO --release]  hold a work order on purpose: patrol's
                                             STALLED WORK ORDER skips it; --release also lifts a land-hold
  codeteam-land MANIFEST queue-run [--once]      test ready entries' integration step as one batch, land each in turn
  codeteam-land MANIFEST recheck-run [--once]    recheck overlapping landings in landing order
  codeteam-land MANIFEST validate-run [--once]   validate the newest landing commit, then run Stage 7 on a pass;
                                             under [land] v55 validate the base's tip, with no Stage 7;
                                             on a team whose manifest names a top-level validate, run no
                                             validation and promote nothing: the publisher promotes by hand
  codeteam-land MANIFEST validate-suite [--only NAME]...  run the repo's integration (RIT) and validation folders,
                                             side by side, or only the named steps (a load-failure rerun: exit 1
                                             when a name matches none)
  codeteam-land MANIFEST promote [HASH]          run Stage 7 now; defaults to the newest passing validation commit
                                             (refused under [land] v55)
  codeteam-land MANIFEST alpha-bisect HASH       find and confirm a bad landing with validation probes and report it
  codeteam-land MANIFEST host-reserve HOST MINUTES --reason WHY   no new Stage 6 run starts on HOST meanwhile (D510)
  codeteam-land MANIFEST host-release HOST      end this team's reservation of HOST
  codeteam-land MANIFEST land-one WO             land one checked entry now, running its owed integration step alone first
  codeteam-land MANIFEST land-hold WO --because WHY | land-hold WO --release   hold a queue entry, saying why, or release it;
                                             [land] v55: WO may be a squash's CHANGE, held out of every batch
  codeteam-land MANIFEST land-next WO
  codeteam-land MANIFEST revert WO               revert a landed work order, as a landing of its own
  codeteam-land MANIFEST doc-fix WO -m MESSAGE   the Stage 3 reviewer commits its comment and doc fixes and its moves
                                                 of misfiled tests into integration or validation (D574, D576)
  codeteam-land MANIFEST install-hook            install the union logs and unset codeteam's config hook (Wuji's guard holds the refs)
  codeteam-land MANIFEST ensure-ccwuji           [land] v55: set the repository up for ccwuji once (an entry for runtime's init)
  codeteam-land MANIFEST accept-positions        [land] v55: record integration's and base's current tips as the guarded ones,
                                             first writing the publication rows of the landings base reached, closing their --fixes,
                                             filing their squash FIX-FORWARD lines and closing the landing they finish
  codeteam-land MANIFEST file-fix-forwards CHANGE...   [land] v55: file each named published change's squash FIX-FORWARD lines (as publish does; a line already filed is skipped)
  codeteam-land MANIFEST keep-sync BRANCH        [land] v55: fast-forward a branch_keep branch (not the base) to origin's copy
  codeteam-land MANIFEST docs-next              the docs queue's next job as JSON (consecutive jobs on the same files as
                                             one), null when none is pending
  codeteam-land MANIFEST docs-done ID            mark the docs queue done through job ID (exit 5: no job ID)
  codeteam-land MANIFEST docs-review-count     the docs reviews' GOOD and FIX totals ([land] docs_review)
  codeteam-land MANIFEST docs-land WO [--job ID] [land] v55: squash the docs seat's request WO alone and approve it to land; --job: the docs-next job id it follows
                                             at once (exit 5: not a staff-as-orc cut, or withdrawn as not docs-only)
  codeteam-land MANIFEST finding CHANGE --zone Z --where W --severity 1|2|3 --kind K --what TEXT [--belongs B]
                                             [land] v55: a finding on a published change (its ID or a unique prefix),
                                             sent to the zone's coordinator to fix in its next squash; or
                                             finding CHANGE --same-as ID to agree with one already filed
  codeteam-land MANIFEST findings [CHANGE] [--open] [--zone Z] [--json]   the findings, of one change or feature
  codeteam-land MANIFEST findings-count [--zone Z] [--until TIME] [--json]   the findings counted by kind, Reason: and raiser
  codeteam-land MANIFEST tool-check [PATH ...] [--wo WO]   the check slot's cctao check, or [land] check_command.
                                             With --wo, invoke from any folder: the check runs in the work order's
                                             recorded folder, with relative PATHs taken from there. Otherwise it runs
                                             at the git top. Findings are recorded under WO (default: the work order whose
                                             tree it is; in the integration folder, the first squash waiting for a
                                             verdict; else the folder's name) (exit 0: clean, or findings that only
                                             warn: rule, security or covers-nothing; 2: the check could not run; 5:
                                             cctao's engine failed). With no PATH in a request folder, cctao checks
                                             the files the request's own diff adds or changes. With nothing uncommitted,
                                             tool-check records its exit and
                                             the folder's tree in checks/WO.jsonl; join needs a passing record on
                                             the request's last commit's tree (else exit 3)
  codeteam-land MANIFEST tool-check --set NAME   [land] v55: one check of landing set NAME's merged pins
                                             (<zone>:<wo>@<commit>) in a temporary checkout; each source not joined
                                             gets a row keyed by the composition id, judged on its own diff's lines
                                             (exit 0; 2: the check could not run: no such set, a stale member
                                             down the set chain, an empty own diff, pins that do not merge
                                             cleanly; 5: cctao's engine failed)
  codeteam-land MANIFEST g7-check ZONE=FOLDER ...   G7's check over the reached folders: one ZONE_CHECK_CMD run, or make
                                             check when it is empty (exit: the check's)
  codeteam-land MANIFEST reviewed CHANGE         [land] v55: a reviewer after publish has read the published change
  codeteam-land MANIFEST layers --change CHANGE [--json]   [land] v55: the layer violations the published change added

Exit codes: 0 done; 1 command failure; 2 conflict or argument error; 3 check failed or hung, or the work moved and
must be checked again; 5 refused.
State: git refs (wo/<zone>/<wo>, refs/landed/<wo>), <root>/land/{queue,reviews,wo}/, landed.log,
land/load-failures.jsonl (validation load failures, v5.4 and v5.5);
under [land] v55 also <root>/land/v55-positions.json, v55-stopped.json, v55-landing.json (the landing waiting for its
verdict), v55-sets.json (the landing sets), v55-published.jsonl, v55-stamps.jsonl (the G8 docs stamp records),
v55-fixes.json (the findings each squash fixes), v55-fold-sent.json (the conflicted commits last sent to each zone's
coordinator), v55-reviewed.jsonl (reviews after
publish), v55-bisect.jsonl (validation runs of a bisect), v55-moves.json (zones put off to
a later pass, whose move was refused for conflicts or by ccwuji, or whose move failed), jj-config.toml, ccwuji-setup.json,
approvals/<commit_id>.json (a zone's approval, at its squash's commit) and
sent-back/<change_id>.json (findings Kong sent back; a dropped round keeps a `dropped` entry),
withdrawn/<change_id>.json (a withdrawn squash), the bookmarks zone/<zone>, the integration folder
<root>/jj-integration, a G8 docs stamp's folder <root>/stamps/<name> while it is cut, the zone folders
<root>/zwt/<zone> and the request folders <root>/wo/<zone>/<wo>, and refs/archive/squash/<change_id> (a withdrawn
squash's last commit).
"""
