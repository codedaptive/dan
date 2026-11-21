from zone_guard.config import LANE, MOOT, ORC, ZONE
from zone_guard.lane_rule import lane_rule
from zone_guard.walls import walls

# The zoned notices name the documentation exception so agents know they may edit
# their zone's own SPEC and INTERFACE. lane_walls.owns_doc enforces the exception;
# rule_text omits it from the whole-repo walls notice. tests/runtime/tests/zone-guard.sh (also pinned by the cli
# lane), zone/tests/zone-guard-doc-exception.sh and zone/tests/zone-guard-moot-owns.sh pin this
# phrase: a change to it is a change to all three.
DOC_EXCEPTION = (", plus your zone's own SPEC and INTERFACE in `docs/reference` or "
                 "`docs/internal/reference` and their `docs/_public` copies")


def rule_text():
    if walls():
        return (f"You work for the {LANE} lane. You may run and build anything in the repo, but these "
                "belong to other lanes and you never edit them: "
                + ", ".join(f"`{x}` ({n})" for n, x in other_owned()) +
                f". A change one of them needs goes to {ORC} as a NOTE naming the file and what it needs; "
                "the lane that owns it makes it. A guard refuses edits there.")
    own = ", ".join(f"`{x}`" for x in [ZONE, *lane_rule().owns])
    if not MOOT:
        return (f"You work for the {LANE} lane, in zone {own}, and nowhere else. Edit, build and test "
                "only what is there" + DOC_EXCEPTION + ". When other code needs a change, say so in your report (the lane sends "
                f"{ORC} a NOTE naming the file and what it needs): its own lane does that work. "
                "A guard refuses edits, builds and tests outside the zone.")
    # The guard allows the owns paths too, so the notice must name them beside the zone.
    dirs = " or ".join(f"DIR={x}[/...]" for x in [ZONE, *lane_rule().owns])
    return (f"You work for the {LANE} lane, in zone {own}, and nowhere else. "
            f"Edit only files under {own}" + DOC_EXCEPTION + ". Build and test only through your zone's targets "
            f"(make zone-test, make zone-test-one {dirs}, make test-one {dirs}). "
            "Other zones' code compiles as your dependencies; you never edit it, test it, run its "
            "tests or build it on its own. When other code needs a change or a re-test, say so in "
            f"your report (the lane sends {ORC} a NOTE naming the file and what it needs): its own "
            "lane does that work, and Nagatha's integration run tests the whole product. "
            "A guard refuses edits, builds and tests outside the zone.")


def other_owned():
    """[(lane, path or glob)] that other lanes own: their zone folder and their `owns`."""
    return lane_rule().others()
