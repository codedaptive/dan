from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def land_role_values(t) -> dict[str, str]:
    """The Kong and Nagatha landing roles' branch, promotion and move-over review text. A landing lab has one
    branch and no promotion, so its text names only the base (D466)."""
    B, L = t.base, f"{host.TOOL_DIR / 'bin' / 'codeteam-land'} {t.manifest}"
    if host.lab_lands(t):
        return {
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
