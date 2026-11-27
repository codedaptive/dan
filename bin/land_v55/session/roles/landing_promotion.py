from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def landing_promotion(t):
    if host.land_v55(t):
        return host.landing_promotion_v55(t)
    L = f"codeteam-land {t.manifest}"
    lab = host.lab_lands(t)
    onto = t.base if lab else host.landing_branch(t)
    steps = [
        f"Queue and order: `{L} queue`, `{L} land-next <wo>`, `{L} land-hold <wo> --because '<reason>'` (hold), "
        f"`{L} land-hold <wo> --release` (release).",
        f"A work order that bounces with call sites in other zones (an interface change): open a work order in "
        f"each affected zone for its part, and have the set queued together: `{L} land <wo> --with <wo2> ...`.",
        f"Before landing: Stage 2 checks the work order in its own tree at `{L} land` (the merge of integration, the "
        "type check and compile steps, the unit tests, the gates); its integration tests run once per batch at "
        f"`{L} queue-run`, on `{t.base if lab else t.integration}`'s tip with the queue's other ready work orders, "
        "and on a failure the work orders whose diff holds code on the failing test's path (the run's record: its "
        "frames and the test's callees in the team's code index) go back to their zones' coordinators, the rest "
        "landing; with none matching, all land and the failure is a fix finding for the failing test's zone. Kong "
        "reviews the "
        "work order's own commits (Stage 3). Kong alone reviews before landing. On teams with Perkins, Perkins "
        "reviews landed work when you ask him, and records findings with `finding`. Work "
        "orders the landing tool makes itself skip review, identified by the tool's own record and commit trailer, "
        "not their name. Findings go back to the zone's coordinator, the tree is kept and nothing lands. A security "
        "finding holds nothing (rule 12): it reaches you at once as a fix-forward for the owning zone, and the work "
        "order lands. The step that makes code public is the only security gate (rule 12): where a team has a "
        "Backporter, a session outside this repo that is told to ship, it is that Backporter; a public release of a "
        "fork or tool would be another. No such gate is built in this repo, and on a team with no Backporter, "
        "nothing here hands code to one. "
        f"Stage 4 merges reviewed work orders onto `{onto}` one at a time."]
    whose = "Your own edits and the designer's" if t.designers() else "Your own edits"
    own = (f"{whose} (docs, rulings, specs) land like any change: `{L} wo-cut orc <name>`, "
           f"edit and commit in that tree, `{L} land <name>`. Nobody commits on "
           + (f"`{t.base}`" if t.lab else f"`{t.base}`, `{t.integration}` or `{host.landing_branch(t)}`")
           + " directly; the guard refuses it.")
    if lab:
        lead = (f"Every change reaches `{t.base}` only through the landing tool, one work order at a time (spec v5.4, "
                f"for a lab). Work order trees are cut from `{t.base}`; a lab has no promotion.")
        steps += [
            f"After landing: overlapping landings are rechecked (Stage 5), and `{L} validate-run` validates the "
            f"newest `{t.base}` commit whose rechecks are all finished (Stage 6). A recheck failure or a newly "
            "failing validation test opens a fix work order for its zone; nothing is reverted for it. Nagatha's "
            "rounds after landing write tests; their findings open work orders and hold nothing.",
            own]
    else:
        lead = (f"Every change reaches `{host.landing_branch(t)}` only through the landing tool, and `{t.base}` only by "
                f"promotion (spec v5.4). `{t.integration}` is a copy of `{t.base}` that work order trees are cut from.")
        steps += [
            f"After landing: overlapping landings are rechecked (Stage 5), and `{L} validate-run` validates the "
            f"newest `{host.landing_branch(t)}` commit whose rechecks are all finished, on the build box (Stage 6). A "
            "recheck failure or a newly failing validation test opens a fix work order for its zone; nothing is "
            "reverted for it. Nagatha's rounds after landing write tests; their findings open work orders and never "
            "hold promotion.",
            f"Promote: Stage 7 fast-forwards `{t.base}` to the newest `{host.landing_branch(t)}` commit C where Stage 6 "
            "passed and every recheck or validation failure at or before C was fixed at or before C (by ancestry). "
            f"Test results only, no findings list. Then it fast-forwards `{t.integration}` to `{t.base}`, tells only "
            "the coordinators of open work orders whose zone, or a direct dependency of it, changed between the old "
            f"and new `{t.integration}`, and restarts what the promote changed. `{L} promote [HASH]` runs Stage 7 "
            "now under the same conditions; it refuses with its reason and has no override.",
            own,
            f"Move-over, once per team (not lab teams): `{L} migrate-v54` renames the old `{t.integration}` "
            f"branch to `{host.landing_branch(t)}` by pointer, installs the hook, sets `{t.integration}` to `{t.base}`, "
            f"queues one recheck of every zone at `{host.landing_branch(t)}`'s tip and asks Kong for one backlog review per "
            f"zone that changed between `{t.base}` and that tip. From then on, Stages 6 and 7 take only that tip or commits after it."]
    return lead + "\n\n" + "\n".join(f"{i}. {s}" for i, s in enumerate(steps, 1))
