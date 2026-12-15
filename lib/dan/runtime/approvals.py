from __future__ import annotations
from dan.runtime import role_text

from dan.manifest.reader import runs_ccjin
from dan.runtime.policy import approval_mode, review_mode, role_jin_version

from .resources import Resources

_PUBLISH_FILES_LINES = "The landing tool files each `FIX-FORWARD:` line of the squash message at publish."
_SQUASH_FINDINGS = (
    f"{_PUBLISH_FILES_LINES} "
    "Include every finding your leads hand back in `-m <message>` (step 5), one line each, at column 0, "
    "in the form `FIX-FORWARD: <file:line> sev <1-3> (<zone>) <kind>: <what>`. "
    "Choose a kind from spec, architecture, boundary, layer, security, test, comment, convention or other. "
)

# nagatha-v55.md's, zone-v55.md's and perkins-land.md's approval text when Kong approves (approval_mode "kong"): the words those templates
# carry for Kong, so a team with `[land] approval` unset renders Kong's text unchanged.
_KONG = {
    "approver": "Kong",
    "perkins_before_landing": "Kong alone reviews before landing",
    "nagatha_ready_from": "Kong gives you",
    "nagatha_pending_approval": " (Kong is reviewing it)",
    "nagatha_shared_conflicts": "",
    "zone_lead_spec_check": "Kong check",
    "zone_comment_only_g5": (
        "and Kong's G5 review of the zone's squash still reads it like any other change. "
        "`doc-fix` is Kong's own, for his findings only: never use it for a comment-only "
        "request."
    ),
    "zone_send_for_approval": 'Then message Kong "ready for approval" with the squash\'s change ID',
    "zone_g5_fixes": (
        " Kong fixes doc and comment findings and moves misfiled tests himself (fact 12c82fd6): his fix "
        "is folded into the squash, which keeps its change ID."
    ),
    "zone_moved_approval": (
        "the landing script re-records its approval when nothing in it changed, or when the only "
        "change since the commit Kong reviewed is his recorded fix."
    ),
    "zone_withdraw_retired": "its review is closed and Kong (and Nagatha, when approved) are told",
    "zone_withdraw_told": (
        "The tool tells Kong the change ID and the reason, and Nagatha too when the squash was approved."
    ),
    "zone_rework_review": "Kong reviews what changed.",
}


# The same slots when the landing tool approves (SPEC v5.5 §21): no seat reviews a squash before it lands, Nagatha
# resolves the shared-file conflicts at G6 (§8 step 1), and every finding comes after the publish, fix-forward.
_SCRIPTED = {
    "approver": "the landing tool",
    "perkins_before_landing": "no seat reviews before landing: the landing tool approves each squash",
    "nagatha_ready_from": (
        "The landing tool approves each squash itself (SPEC v5.5 §21.2), with no seat reviewing it "
        "before it lands, and sends you the READY with"
    ),
    "nagatha_pending_approval": " (a zone is about to make its squash)",
    "nagatha_shared_conflicts": (
        " A member conflicted only in `Cargo.toml`, `Cargo.lock` or shared list files (the manifest's `[land] "
        "shared_lists`) never goes back to its zone (SPEC v5.5 §21.2): you resolve the conflict at G6 by §8 step 1's "
        "rules, and the batch goes on with the resolved merge. `Cargo.lock`: cargo regenerates it (`cargo metadata` "
        "or `cargo check`), never by hand. `Cargo.toml`: keep both sides' changes; where both changed the same value, "
        "a dependency's version takes the newer version that satisfies both, a list (a dependency's features, the "
        "workspace members) takes both sides' items, a dependency one side removed and the other changed stays with "
        "the change, and any other value takes the side under which the merge compiles (`cargo check`), or the "
        "later-approved squash's side when both do. A shared list file: keep both sides' entries, and an entry both "
        "sides added alike once; where both changed the same entry, one that one side removed and the other changed "
        "stays with the change, else take the later-approved squash's version and tell the zone whose version was "
        "dropped. The landing record names the resolution. A member that also conflicts in any other file goes back "
        "for that file."
    ),
    "zone_lead_spec_check": "spec-guard check",
    "zone_comment_only_g5": "and the landing tool approves the zone's squash with it like any other change (G5).",
    "zone_send_for_approval": (
        "The landing tool then approves the squash itself (step 6) and records the approval "
        "against the squash's change ID"
    ),
    "zone_g5_fixes": "",
    "zone_moved_approval": (
        "the landing tool approves its new commit again, as it approves every new commit of the squash (G5)."
    ),
    "zone_withdraw_retired": "and Nagatha is told when the squash was approved",
    "zone_withdraw_told": "The tool tells Nagatha the change ID and the reason when the squash was approved.",
    "zone_rework_review": "the landing tool approves its new commit again (G5).",
}


# The short review phrases of kong-v55.md and zone-v55.md: (send-back text, fix-forward text).
_SHORT = {
    "kong_since_last": ("(approved or sent back)", "(approved)"),
    "kong_full_list": ("you send one full list", "you file one full list once the squash is published (step 5)"),
    "kong_approve_when": ("Clean", "Approve, findings or not"),
    "kong_approve_row": (
        "Approve a clean squash",
        "Approve the squash (code findings are filed after publish, step 5)",
    ),
    "kong_withdrawn": (
        "no further review, approve or send-back on that change ID. Its approval and send-back record no longer count",
        "no further review or approval on that change ID. Its approval no longer counts",
    ),
    "zone_withdrawn": ("Its approval and send-back record no longer count", "Its approval no longer counts"),
}


class Approvals(Resources):
    def approval_role_values(self, t) -> dict[str, str]:
        """The Nagatha, zone coordinator and Perkins role text that names who approves a squash, by approval_mode. When the
        landing tool approves, this also replaces _review_values' `zone_kong_review` (land_role_values merges these after
        _review_values), since no seat reviews and every finding is fixed forward. Values are filled here, never with a
        placeholder: render() fills keys in order and these come after `land` and `orc`."""
        if approval_mode(t) != "scripted":
            return _KONG
        ccjin = ""
        if version := role_jin_version(t):
            target = "its commit" if version == 2 else "it for the zone's unit and zone checks"
            ccjin = f" and, on this ccjin team, `{self.CCJIN} proven` passes on {target}"
        return {
            **_SCRIPTED,
            "zone_kong_review": (
                "The landing tool approves the squash itself (SPEC v5.5 §21.2): no seat reviews it before it lands. It "
                f"approves a squash that would merge onto integration cleanly{ccjin}, records the approval against the "
                "change ID and the commit ID, and sends Nagatha the READY; each new commit of the squash, a rework "
                "included, is approved again the same way. A conflict only in `Cargo.toml`, `Cargo.lock` or a shared list "
                "file counts as clean: Nagatha resolves it at landing. Not approved, the tool tells you the conflicted "
                "files or the unproven checks: each is a request for a lead, and when they are fixed you squash again "
                f"(step 5). Nothing else sends a squash back before it lands. {_SQUASH_FINDINGS}"
                "After publish the tool's checks and reviews file all other findings fix-forward (SPEC v5.5 §21.3). "
                "Each finding reaches you as a FIX-FORWARD request (below). "
                "A comment or doc finding you run as a comment-only request (step 1); a misfiled test is "
                "moved by an ordinary request for a lead, since a move is not comment-only."
            ),
        }

    @staticmethod
    def ccjin_values(t, lane, ccjin) -> dict[str, str]:
        """Override zone-v55's G1–G3 instructions only for teams using Jin."""
        version = role_jin_version(t)
        if version is None:
            return {}
        if version == 2:
            ccjin = role_text.JIN2_CLI
        show = f"`{ccjin} show`"
        if version == 2:
            run = f"`{ccjin} prove`"
            plan = f"`{ccjin} prove --plan`"
            read = f"{plan} and {show}"
            batches = f"{run} until it no longer exits 5"
            checks = f"a request's checks. Its lead runs {batches}"
            g1 = f"the lead runs {batches} and reads its short report"
            join = f"{plan} names what the move left unproven. Run G1 again with {batches}"
            allowed = f"{run}, {show}"
        else:
            selector = (
                " ".join(lane["jin_checks"]["unit"]) if lane.get("jin_checks") else f"--level unit {lane['path']}"
            )
            run = f"`{ccjin} run {selector}`"
            read = f"`{ccjin} status` and {show}"
            checks = f"a request's unit checks: its lead runs them as {run}"
            g1 = f"the lead runs {run} itself and reads its short report (no test runner is started)"
            join = f"`{ccjin} status {selector}` names what the move left unproven; run G1 again as {run}"
            allowed = f"`{ccjin} run`, `{ccjin} status`, {show}"
        return {
            "ccjin_tests": f" The one exception is {checks}.",
            "g1_tests": g1,
            "g2_review": f"reads {read} and runs nothing",
            "lead_review": f"\n- Change review in G2: the reviewer reads {read}; nothing runs.",
            "join_rerun": join,
            "lead_ccjin": f", {allowed}",
        }

    def land_role_values(self, t) -> dict[str, str]:
        """The Kong and Nagatha landing roles' branch, promotion and move-over review text, and the Kong and zone
        coordinator review text of review_mode (self._review_values), then the Nagatha and zone coordinator text of who
        approves a squash (approval_role_values, merged after self._review_values so it can replace `zone_kong_review`). A landing lab has one
        branch and no promotion, so its text names only the base."""
        B, L = t.base, self.land_cmd(t)
        if self.lab_lands(t):
            return {
                **self._review_values(t, L),
                **self.approval_role_values(t),
                "land_branches": f"`{B}`",
                "kong_move_over": "",
                "land_onto": B,
                "rounds_hold": (
                    "hold nothing; your integration tests stop a landing at Stage 2 and run again in Stage 5's recheck"
                ),
                "promotion_bullet": f"- A lab has no promotion: Stage 4 lands work on `{B}` itself.",
                "changelogs": (
                    "A lab has no promotion, so no document stamp runs and nothing writes the "
                    "`<STEM>_CHANGELOG.md` entries; you write none and land no changelog work order."
                ),
                "kong_changelog_step": (
                    "A lab has no promotion, so no document stamp places a changelog entry: write none (D468)."
                ),
            }
        return {
            **self._review_values(t, L),
            **self.approval_role_values(t),
            "land_branches": f"`landing` or `{t.integration}`",
            "kong_move_over": (
                f" At a team's move-over, review each zone's whole diff between `{B}` and `landing` once. Record "
                f"findings with `{L} finding v54-backlog-<zone> --zone <zone> --where <file:line> --severity 1|2|3 "
                f"--kind <kind> --what <text>`, then run `{L} reviewed backlog-<zone>`. Per SPEC v5.5 §9 step 7: "
                "comment and doc findings join the zone's docs-only work order, which you cut and land, except a doc "
                "finding in a docs/design/ or rules/ .md, which is one fix-forward for the file's owner; severity 3 "
                "code findings join the zone's fix-forward for the day and are never a fix-forward on its own; "
                "severity 1 and 2 code findings are one fix-forward each."
            ),
            "land_onto": "landing",
            "kong_changelog_step": (
                "When done with a work order, write its changelog entry to "
                f"`{t.ledger(t.guard) if t.guard else ''}/changelog/<wo>.md`: "
                "`- <YYYY-MM-DD> — <wo> (<K and R ids>): <what changed>`."
            ),
            "rounds_hold": (
                "never block promotion; your integration tests stop a landing at Stage 2 and hold promotion "
                "through Stage 5's recheck"
            ),
            "promotion_bullet": (
                f"- Promotion is Stage 7 and the tool's: the validation runner (`{L} validate-run`) promotes on test "
                "results only, taking the newest `landing` commit where Stage 6 passed and every recheck or validation "
                "failure at or before it was fixed at or before it. An open fix or finding does not by itself stop it; "
                f"the test-failure ancestry condition still applies. When {t.orc_name()} asks for a promotion sooner, "
                f"`{L} promote [HASH]` runs Stage 7 now, refusing with its reason and with no override."
            ),
            "changelogs": (
                "The promotion's document stamp writes them: each work order's entry goes into the "
                "`<STEM>_CHANGELOG.md` beside each document the promotion stamps for that work order, taken from "
                f"`{t.ledger(t.guard) if t.guard else ''}/changelog/<wo>.md` when {t.guard or t.orc_name()} has "
                "written it, else the work order's first commit subject. You write no changelog entries and land no "
                "changelog work order; a promotion never waits for them."
            ),
        }

    def _review_values(self, t, L) -> dict[str, str]:
        """Kong's review phrases (_SHORT), step 5, its comment-fix fallback and finding command rows, and the zone
        coordinator's G5 and withdrawal text, for review_mode: the manifest's `review`, or "scripted" when the landing
        tool approves, which takes the fix-forward text (approval_role_values replaces its `zone_kong_review`). The values
        are filled here: render() fills keys in order and these come after `land` and `orc`, so a placeholder inside them
        would stay unfilled."""
        send_back = review_mode(t) == "send-back"
        short = {k: pair[0 if send_back else 1] for k, pair in _SHORT.items()}
        security = (
            "\n   A security finding is never sent back and never holds your approval: approve the squash"
            f"{', unless your other findings hold it.' if send_back else '.'} Raise it to {t.orc_name()} at once: one "
            "NOTE with its severity, `file:line` and owning zone. Once the squash is published to the base branch, "
            f"record it: `{L} finding <change> --zone <zone> --where <file:line> --severity <1-3> --kind security "
            '--what "<text>"`. Filing it opens the FIX-FORWARD request in the owning zone. The step that makes code '
            "public is the only security gate (rule 12): where a team has a Backporter, a session outside this repo "
            "that a promote's PUSHED tells to ship, it is that Backporter; a public release of a fork or tool would be "
            "another. No such gate is built in this repo, and on a team with no Backporter, or in a flow with no "
            "promote, nothing here hands code to one. A security finding holds nothing on the private branches."
        )
        if send_back:
            return {
                **short,
                "kong_code_findings": (
                    f"Code findings, other than security: `{L} send-back <change> <commit> --finding <file:line> "
                    "<severity> <what> ...`, one `--finding` per finding, severity 1 to 3. It records them, removes any "
                    "earlier approval of the change and sends them to the zone's coordinator (the orchestrator for orc); "
                    "nothing lands, and it opens no fix work order. It refuses a commit that is no longer the change's "
                    "current one. The zone fixes them and sends the squash again. When the review also has doc, comment "
                    "or misfiled-test findings, send the code findings alone and fix the others in the same review (step "
                    "6). Doc, comment and misfiled-test findings that you fix in the same review never send work back and "
                    "are never held for a later re-review. A small-files breach in new or changed code is never sent back "
                    "and holds nothing, also in a review that sends code findings back: you never edit code yourself, so "
                    "once the squash is published, record it as a fix-forward to the owning zone with "
                    f"`{L} finding <change> --zone <zone> --where <file> --severity <1-3> --kind convention --what "
                    '"small-files rule <n>: <what>"`.' + security
                ),
                "kong_fix_fails": "send it back (step 5).",
                "kong_finding_rows": (
                    f"| Send code findings back | `{L} send-back <change> <commit> --finding <file:line> <severity> "
                    "<what> ...` |\n| Drop a placeholder or mistaken send-back round (you run it): `findings --open` "
                    f"stops listing it; G8's hold stays, so re-approve the commit | `{L} sent-back-drop <change> "
                    "--reason <why>` |"
                ),
                "zone_kong_review": (
                    f"Kong reviews the squash by its change ID. Kong sends only code findings back, with `{L} "
                    "send-back`: they reach you as a REQUEST with the change ID, the commit he reviewed and each finding "
                    "by file:line and severity. Nothing lands, and no fix work order is opened: each finding becomes a "
                    "request for a lead; when they are fixed, squash again and send the change ID again. Kong reviews "
                    "only what changed since his last review."
                ),
            }
        finding = f"`{L} finding <change> --zone <zone> --where <file:line> --severity"
        return {
            **short,
            "kong_code_findings": (
                "Code findings, other than security, never send the squash back: you never send code back. Approve the "
                "squash (step 4); only a merge conflict (step 2) or failing landing tests stop a squash. An "
                "evidence-missing finding (a test not shown: a test that does not prove what it claims, or a named case "
                "with no test; a missing receipt is not one) is a code finding like any other: you file it after the "
                "publish, with `--kind test`, and it never holds your approval. Once the squash is published to the base "
                "branch, file only your own code findings with "
                f'{finding} <1-3> --kind <kind> --what "<text>"`, one call per finding. '
                f"{_PUBLISH_FILES_LINES} "
                "You file none of those by hand. Each finding opens a FIX-FORWARD request in the owning zone, "
                "and the zone's next squash carries the fix up "
                f"(`{L} squash <zone> --fixes <id>`). An interface flaw against the spec is filed as kind boundary, "
                "severity 1 (`--kind boundary --severity 1`). In the same review, warn each zone that calls that interface "
                "(find them with the team's code index or grep): one NOTE on its lane channel to its coordinator, "
                f"`{t.cmd('say')} <zone> {t.guard or t.orc_name()} NOTE <coordinator> "
                '"<interface>: build nothing new on it until its fix-forward is published"`. The squash still lands. Doc, '
                "comment and misfiled-test findings you still fix yourself in the same review (step 6). A small-files "
                "breach in new or changed code holds nothing: you never edit code yourself, so once the squash is "
                f"published, record it as a fix-forward to the owning zone with `{L} finding <change> --zone <zone> "
                '--where <file> --severity <1-3> --kind convention --what "small-files rule <n>: <what>"`.' + security
            ),
            "kong_fix_fails": "file it once the squash is published (step 5).",
            "kong_finding_rows": (
                f"| File your own code finding after publish (step 5) | {finding} <1-3> "
                '--kind <kind> --what "<text>"` |\n| File an interface flaw against the spec after publish (step 5) | '
                f'{finding} 1 --kind boundary --what "<text>"` |'
            ),
            "zone_kong_review": (
                "Kong reviews the squash by its change ID and sends nothing back: he approves it, and only a merge "
                f"conflict or failing landing tests stop a squash. {_SQUASH_FINDINGS}"
                "After publish Kong files his own code findings. Each finding reaches you as a FIX-FORWARD request "
                "(below). Queue each fix-forward request as your zone's next work order, "
                "ahead of feature work, a boundary finding (an interface flaw against the spec, severity 1) first. Kong "
                "warns each zone that calls an interface with a boundary finding: when you are warned, start no new work "
                "on that interface until its fix-forward is published."
            ),
        }

    runs_ccjin = staticmethod(runs_ccjin)
