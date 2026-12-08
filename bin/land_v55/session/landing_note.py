from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs

# The v5.5 note's approval and findings text, by review_mode: Kong approves and either sends findings back or files
# them forward, or (scripted, SPEC v5.5 §21) the landing tool approves and the checks after the publish file them.
_APPROVAL_V55 = {
    "send-back": "approved by Kong (G5) and landed by Nagatha; findings go back to the zone's coordinator.",
    "fix-forward": ("approved by Kong (G5) and landed by Nagatha; Kong sends no findings back: after the publish each "
                    "code finding goes to the zone's coordinator as a FIX-FORWARD request."),
    "scripted": ("approved by the landing tool (G5) and landed by Nagatha; no finding goes back before it lands: "
                 "after the publish the landing tool's checks and reviews file each finding as a FIX-FORWARD request "
                 "to the zone's coordinator."),
}


def landing_note(t) -> str:
    """The branch paragraph of a landing team's roles; empty for a team that does not land with codeteam-land. On
    v5.5 it names who approves a squash and how findings travel, by review_mode (scripted: the landing tool)."""
    if not host.landing(t):
        return ""
    # SPEC v5.5 §2, §8-§10: orc is a zone, there is no promotion step, and base moves only at the publish (G8).
    if host.land_v55(t):
        return ("\n\nOn a team that lands with codeteam-land (branch flow v5.5, `docs/design/SPEC-branch-flow-v5.5.md`): "
                f"`{t.base}` holds proven code and moves only when the landing script publishes a squash (G8); "
                f"`{t.integration}` is where one approved squash at a time is landed and tested (G6-G7). Each zone's "
                "work goes up as one squash, " + _APPROVAL_V55[host.review_mode(t)]
                + " A publish is the last step; `validate-run` tests the tip of "
                f"`{t.base}` and failures are fixed forward. Only the landing script moves `{t.base}` and "
                f"`{t.integration}`; nobody commits on them.")
    # A lab lands on its base itself: no integration or landing branch (Designer-Aimodel #6794 via creator #4277; D461).
    if getattr(t, "lab", False):
        return ("\n\nA lab lands with codeteam-land on its one branch (branch flow v5.4, "
                "`docs/design/SPEC-branch-flow-v5.4.md`, for a lab): every work order tree is cut from "
                f"`{t.base}`, Kong reviews each work order before it lands (Stage 3) and sends findings back to its "
                f"zone's coordinator, and Stage 4 merges it onto `{t.base}`. There is no `integration` or `landing` "
                f"branch. Only the landing tool moves `{t.base}`; nobody commits on it directly.")
    return ("\n\nOn a team that lands with codeteam-land (branch flow v5.4, `docs/design/SPEC-branch-flow-v5.4.md`): "
            f"`{t.base}` holds proven code and moves only at Stage 7, by fast-forward; "
            f"`{t.integration}` is a copy of `{t.base}`, fast-forwarded right after it moves, and every work order "
            f"tree is cut from it; `{host.landing_branch(t)}` holds work that has landed and is not yet proven, and moves "
            "only at Stage 4. Kong reviews each work order before it lands (Stage 3) and sends findings back to "
            "its zone's coordinator. Stage 7 promotes on test results only and tells only the coordinators whose "
            "open work orders the promote reaches. Only the landing tool moves the three; nobody commits on them "
            "directly.")
