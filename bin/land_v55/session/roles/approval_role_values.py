from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs

# nagatha-v55.md's, zone-v55.md's and perkins-land.md's approval text when Kong approves (approval_mode "kong"): the words those templates
# carry for Kong, so a team with `[land] approval` unset renders Kong's text unchanged.
_KONG = {
    "approver": "Kong",
    "perkins_before_landing": "Kong alone reviews before landing",
    "nagatha_ready_from": "Kong gives you",
    "nagatha_pending_approval": " (Kong is reviewing it)",
    "nagatha_shared_conflicts": "",
    "zone_lead_spec_check": "Kong check",
    "zone_comment_only_g5": ("and Kong's G5 review of the zone's squash still reads it like any other change. "
                             "`doc-fix` is Kong's own, for his findings only: never use it for a comment-only "
                             "request."),
    "zone_send_for_approval": "Then message Kong \"ready for approval\" with the squash's change ID",
    "zone_g5_fixes": (" Kong fixes doc and comment findings and moves misfiled tests himself (fact 12c82fd6): his fix "
                      "is folded into the squash, which keeps its change ID, and, under jj history, like a rework the "
                      "fold waits while a folder other than the zone's own sits on the squash or on work above it "
                      "(step 5)."),
    "zone_moved_approval": ("the landing script re-records its approval when nothing in it changed, or when the only "
                            "change since the commit Kong reviewed is his recorded fix."),
    "zone_withdraw_retired": "its review is closed and Kong (and Nagatha, when approved) are told",
    "zone_withdraw_told": ("The tool tells Kong the change ID and the reason, and Nagatha too when the squash was "
                           "approved."),
    "zone_rework_review": "Kong reviews what changed.",
}

# The same slots when the landing tool approves (SPEC v5.5 §21): no seat reviews a squash before it lands, Nagatha
# resolves the shared-file conflicts at G6 (§8 step 1), and every finding comes after the publish, fix-forward.
_SCRIPTED = {
    "approver": "the landing tool",
    "perkins_before_landing": "no seat reviews before landing: the landing tool approves each squash",
    "nagatha_ready_from": ("The landing tool approves each squash itself (SPEC v5.5 §21.2), with no seat reviewing it "
                           "before it lands, and sends you the READY with"),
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
        "for that file."),
    "zone_lead_spec_check": "spec-guard check",
    "zone_comment_only_g5": "and the landing tool approves the zone's squash with it like any other change (G5).",
    "zone_send_for_approval": ("The landing tool then approves the squash itself (step 6) and records the approval "
                               "against the squash's change ID"),
    "zone_g5_fixes": "",
    "zone_moved_approval": ("the landing tool approves its new commit again, as it approves every new commit of the "
                            "squash (G5)."),
    "zone_withdraw_retired": "and Nagatha is told when the squash was approved",
    "zone_withdraw_told": "The tool tells Nagatha the change ID and the reason when the squash was approved.",
    "zone_rework_review": "the landing tool approves its new commit again (G5).",
}


def approval_role_values(t) -> dict[str, str]:
    """The Nagatha, zone coordinator and Perkins role text that names who approves a squash, by approval_mode. When the
    landing tool approves, this also replaces _review_values' `zone_kong_review` (land_role_values merges these after
    _review_values), since no seat reviews and every finding is fixed forward. Values are filled here, never with a
    placeholder: render() fills keys in order and these come after `land` and `orc`."""
    if host.approval_mode(t) != "scripted":
        return _KONG
    ccjin = (f" and, on this ccjin team, `{host.CCJIN} proven` passes on it for the zone's unit and zone checks"
             if host.runs_ccjin(t) else "")
    return {
        **_SCRIPTED,
        "zone_kong_review": (
            "The landing tool approves the squash itself (SPEC v5.5 §21.2): no seat reviews it before it lands. It "
            f"approves a squash that would merge onto integration cleanly{ccjin}, records the approval against the "
            "change ID and the commit ID, and sends Nagatha the READY; each new commit of the squash, a rework "
            "included, is approved again the same way. A conflict only in `Cargo.toml`, `Cargo.lock` or a shared list "
            "file counts as clean: Nagatha resolves it at landing. Not approved, the tool tells you the conflicted "
            "files or the unproven checks: each is a request for a lead, and when they are fixed you squash again "
            "(step 5). Nothing else sends a squash back before it lands. After each publish the landing tool's checks "
            "and reviews file every finding fix-forward (SPEC v5.5 §21.3), and each reaches you as a FIX-FORWARD "
            "request (below). A comment or doc finding you run as a comment-only request (step 1); a misfiled test is "
            "moved by an ordinary request for a lead, since a move is not comment-only."),
    }
