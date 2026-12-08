from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def land_role_values(t) -> dict[str, str]:
    """The Kong and Nagatha landing roles' branch, promotion and move-over review text, and the Kong and zone
    coordinator review text of review_mode (_review_values), then the Nagatha and zone coordinator text of who
    approves a squash (approval_role_values, merged after _review_values so it can replace `zone_kong_review`). A landing lab has one
    branch and no promotion, so its text names only the base (D466)."""
    B, L = t.base, host.land_cmd(t)
    if host.lab_lands(t):
        return {
            **_review_values(t, L),
            **host.approval_role_values(t),
            "land_branches": f"`{B}`",
            "kong_move_over": "", "land_onto": B,
            "rounds_hold": ("hold nothing; your integration tests stop a landing at Stage 2 and run again in "
                            "Stage 5's recheck"),
            "promotion_bullet": f"- A lab has no promotion: Stage 4 lands work on `{B}` itself.",
            "changelogs": ("A lab has no promotion, so no document stamp runs and nothing writes the "
                           "`<STEM>_CHANGELOG.md` entries; you write none and land no changelog work order."),
            "kong_changelog_step": ("A lab has no promotion, so no document stamp places a changelog entry: write "
                                    "none (D468)."),
        }
    return {
        **_review_values(t, L),
        **host.approval_role_values(t),
        "land_branches": f"`landing` or `{t.integration}`",
        "kong_move_over": (
            f" At a team's move-over, review each zone's whole diff between `{B}` and `landing` once. Record "
            f"findings with `{L} finding v54-backlog-<zone> --zone <zone> --where <file:line> --severity 1|2|3 "
            f"--kind <kind> --what <text>`, then run `{L} reviewed backlog-<zone>`. Per SPEC v5.5 §9 step 7: "
            "comment and doc findings join the zone's docs-only work order, which you cut and land, except a doc "
            "finding in a docs/design/ or rules/ .md, which is one fix-forward for the file's owner; severity 3 "
            "code findings join the zone's fix-forward for the day and are never a fix-forward on its own; "
            "severity 1 and 2 code findings are one fix-forward each."),
        "land_onto": "landing",
        "kong_changelog_step": ("When done with a work order, write its changelog entry to "
                                f"`{t.ledger(t.guard) if t.guard else ''}/changelog/<wo>.md`: "
                                "`- <YYYY-MM-DD> — <wo> (<K and R ids>): <what changed>`."),
        "rounds_hold": ("never block promotion; your integration tests stop a landing at Stage 2 and hold promotion "
                        "through Stage 5's recheck"),
        "promotion_bullet": (
            f"- Promotion is Stage 7 and the tool's: the validation runner (`{L} validate-run`) promotes on test "
            "results only, taking the newest `landing` commit where Stage 6 passed and every recheck or validation "
            "failure at or before it was fixed at or before it. An open fix or finding does not by itself stop it; "
            f"the test-failure ancestry condition still applies. When {t.orc_name()} asks for a promotion sooner, "
            f"`{L} promote [HASH]` runs Stage 7 now, refusing with its reason and with no override."),
        "changelogs": (
            "The promotion's document stamp writes them: each work order's entry goes into the "
            "`<STEM>_CHANGELOG.md` beside each document the promotion stamps for that work order, taken from "
            f"`{t.ledger(t.guard) if t.guard else ''}/changelog/<wo>.md` when {t.guard or t.orc_name()} has "
            "written it, else the work order's first commit subject. You write no changelog entries and land no "
            "changelog work order; a promotion never waits for them."),
    }


# The short review phrases of kong-v55.md and zone-v55.md: (send-back text, fix-forward text).
_SHORT = {
    "kong_since_last": ("(approved or sent back)", "(approved)"),
    "kong_full_list": ("you send one full list", "you file one full list once the squash is published (step 5)"),
    "kong_approve_when": ("Clean", "Approve, findings or not"),
    "kong_approve_row": ("Approve a clean squash",
                         "Approve the squash (code findings are filed after publish, step 5)"),
    "kong_withdrawn": ("no further review, approve or send-back on that change ID. Its approval and send-back record "
                       "no longer count", "no further review or approval on that change ID. Its approval no longer "
                       "counts"),
    "zone_withdrawn": ("Its approval and send-back record no longer count", "Its approval no longer counts"),
}


def _review_values(t, L) -> dict[str, str]:
    """Kong's review phrases (_SHORT), step 5, its comment-fix fallback and finding command rows, and the zone
    coordinator's G5 and withdrawal text, for review_mode: the manifest's `review`, or "scripted" when the landing
    tool approves, which takes the fix-forward text (approval_role_values replaces its `zone_kong_review`). The values
    are filled here: render() fills keys in order and these come after `land` and `orc`, so a placeholder inside them
    would stay unfilled."""
    send_back = host.review_mode(t) == "send-back"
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
        "promote, nothing here hands code to one. A security finding holds nothing on the private branches.")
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
                f'`{L} finding <change> --zone <zone> --where <file> --severity <1-3> --kind convention --what '
                '"small-files rule <n>: <what>"`.' + security),
            "kong_fix_fails": "send it back (step 5).",
            "kong_finding_rows": (
                f"| Send code findings back | `{L} send-back <change> <commit> --finding <file:line> <severity> "
                "<what> ...` |\n| Drop a placeholder or mistaken send-back round (you run it): `findings --open` "
                f"stops listing it; G8's hold stays, so re-approve the commit | `{L} sent-back-drop <change> "
                "--reason <why>` |"),
            "zone_kong_review": (
                f"Kong reviews the squash by its change ID. Kong sends only code findings back, with `{L} "
                "send-back`: they reach you as a REQUEST with the change ID, the commit he reviewed and each finding "
                "by file:line and severity. Nothing lands, and no fix work order is opened: each finding becomes a "
                "request for a lead; when they are fixed, squash again and send the change ID again. Kong reviews "
                "only what changed since his last review."),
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
            "branch, file each code finding, and each `FIX-FORWARD:` line the lead returned in the squash message, as "
            f'a fix-forward to the owning zone: {finding} <1-3> --kind <kind> --what "<text>"`, one call per finding. '
            "Filing it opens the FIX-FORWARD request in that zone, and the zone's next squash carries the fix up "
            f"(`{L} squash <zone> --fixes <id>`). An interface flaw against the spec is filed as kind boundary, "
            "severity 1 (`--kind boundary --severity 1`). In the same review, warn each zone that calls that interface "
            "(find them with the team's code index or grep): one NOTE on its lane channel to its coordinator, "
            f"`{t.cmd('say')} <zone> {t.guard or t.orc_name()} NOTE <coordinator> "
            '"<interface>: build nothing new on it until its fix-forward is published"`. The squash still lands. Doc, '
            "comment and misfiled-test findings you still fix yourself in the same review (step 6). A small-files "
            "breach in new or changed code holds nothing: you never edit code yourself, so once the squash is "
            f"published, record it as a fix-forward to the owning zone with `{L} finding <change> --zone <zone> "
            '--where <file> --severity <1-3> --kind convention --what "small-files rule <n>: <what>"`.' + security),
        "kong_fix_fails": "file it once the squash is published (step 5).",
        "kong_finding_rows": (
            f"| File a code finding, or a lead's `FIX-FORWARD:` line, after publish (step 5) | {finding} <1-3> "
            '--kind <kind> --what "<text>"` |\n| File an interface flaw against the spec after publish (step 5) | '
            f'{finding} 1 --kind boundary --what "<text>"` |'),
        "zone_kong_review": (
            "Kong reviews the squash by its change ID and sends nothing back: he approves it, and only a merge "
            "conflict or failing landing tests stop a squash. After the publish he files each code finding, and "
            "each `FIX-FORWARD:` line in the squash message, as a fix-forward: each reaches you as a FIX-FORWARD "
            "request (below). List every finding your leads hand back under `FIX-FORWARD:` in the squash message "
            "(`-m <message>`, step 5), one line each. Queue each fix-forward request as your zone's next work order, "
            "ahead of feature work, a boundary finding (an interface flaw against the spec, severity 1) first. Kong "
            "warns each zone that calls an interface with a boundary finding: when you are warned, start no new work "
            "on that interface until its fix-forward is published."),
    }
