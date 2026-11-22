from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def land_role_values(t) -> dict[str, str]:
    """The lane, Kong and Nagatha landing roles' branch, promotion and move-over review text. A landing lab has one
    branch and no promotion, so its text names only the base (D466)."""
    B, L = t.base, f"{host.TOOL_DIR / 'bin' / 'codeteam-land'} {t.manifest}"
    if host.lab_lands(t):
        return {
            "zone_trees": (f"each in its own work order tree cut from `{B}`, the lab's one branch. Nothing reaches "
                           f"`{B}` except through the landing tool,"),
            "land_from": B, "stage2_merge": f"`{B}`", "review_move_over": "", "land_branches": f"`{B}`",
            "stage4_step": (
                "**Stage 4: Landing.** The landing runner merges one reviewed entry at a time onto "
                f"`{B}`, and moves `{B}` only if it has not moved meanwhile. A conflict comes back to the lead with "
                f"the files and the landed work orders it conflicts with. Those are already on `{B}`: the lead "
                f"merges `{B}` (`{L} wo-pull <wo>` or land's Stage 2), resolves the conflict and runs land again. "
                "Once landed, the work order is never sent back; overlapping changes to tested zones go to a "
                "recheck line (Stage 5)."),
            "after_landing_step": (
                "**After landing.** Stage 5 rechecks overlapping landings and Stage 6 validates the newest "
                f"`{B}` commit whose rechecks are all finished; a failure in either opens a fix work order for the "
                "zone that owns the test. A lab has no promotion: landed work is on "
                f"`{B}` at once, and the landing tool sends no message to a zone when `{B}` moves. Take it into an "
                f"open work order at its next stopping point with `{L} wo-pull <wo>` (`land` also does it in "
                "Stage 2)."),
            "other_zone_change": (f"It reaches `{B}` when it lands (Stage 4), and your open work order takes it "
                                  f"with `{L} wo-pull <wo>`; the landing tool sends no notice."),
            "pull_row": f"Take what has landed on `{B}` into an open work order",
            "kong_move_over": "", "land_onto": B,
            "rounds_hold": ("hold nothing; your integration tests stop a landing at Stage 2 and run again in "
                            "Stage 5's recheck"),
            "promotion_bullet": f"- A lab has no promotion: Stage 4 lands work on `{B}` itself.",
            "changelogs": ("A lab has no promotion, so no document stamp runs and nothing writes the "
                           "`<STEM>_CHANGELOG.md` entries; you write none and land no changelog work order."),
            "kong_changelog_step": ("A lab has no promotion, so no document stamp places a changelog entry: write "
                                    "none (D468)."),
        }
    Ib = t.integration
    return {
        "zone_trees": (f"each in its own work order tree cut from `{Ib}`, a copy of the proven `{B}`. Nothing "
                       "reaches `landing` except through the landing tool,"),
        "land_from": Ib, "stage2_merge": f"`{Ib}` (proven code only)",
        "review_move_over": "; for a work order open at the move-over, only its commits not already on `landing`",
        "land_branches": f"`landing` or `{Ib}`",
        "stage4_step": (
            "**Stage 4: Landing.** The landing runner merges one reviewed entry at a time into current `landing`, "
            "and moves `landing` only if it has not moved meanwhile. A conflict comes back to the lead with the "
            "files and the landed work orders it conflicts with. The lead never merges `landing`: the work order "
            f"waits until that work is promoted (you are told, step 7), then merges `{Ib}` (`{L} wo-pull <wo>` or "
            "land's Stage 2), resolves the conflict and runs land again. Once landed, the work order is never sent "
            "back; overlapping changes to tested zones go to a recheck line (Stage 5)."),
        "after_landing_step": (
            "**After landing.** Stage 5 rechecks overlapping landings and Stage 6 validates on the build box; a "
            "failure in either opens a fix work order for the zone that owns the test. Stage 7 promotes to "
            f"`{B}` the newest `landing` commit where Stage 6 passed and every recheck or validation failure at or "
            f"before it was fixed at or before it, on test results only, then fast-forwards `{Ib}` to it. If the "
            "promote changes the zone of one of your open work orders, or a direct dependency of it, you are told "
            f"what was promoted: merge `{Ib}` into that work order at its next stopping point (`{L} wo-pull <wo>`; "
            "`land` also does it in Stage 2). No one else is told."),
        "other_zone_change": (f"It reaches `{Ib}` when Stage 7 promotes it; you are told then, and your open work "
                              f"order takes it with `{L} wo-pull <wo>`."),
        "pull_row": f"Take what has been promoted (`{Ib}`) into an open work order",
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
