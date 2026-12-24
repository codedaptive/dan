from dan.hooks.zone_guard.jin_team import jin_team
from dan.hooks.zone_guard.lane_rule import lane_rule
from dan.hooks.zone_guard.route_for_tests import route_for_tests
from dan.hooks.zone_guard.walls import walls

# The zoned notices name the documentation exception so agents know they may edit
# their zone's own SPEC and INTERFACE. lane_walls.owns_doc enforces the exception;
# rule_text omits it from the whole-repo walls notice. zone/tests/zone-guard-doc-exception.sh and
# zone/tests/zone-guard-moot-owns.sh check that the notice names these three folders: a change to them is a
# change to both.
_DOC_EXCEPTION = (", plus your zone's own SPEC and INTERFACE in `docs/reference` or "
                 "`docs/internal/reference` and their `docs/_public` copies")


def rule_text(ctx):
    route = route_for_tests(ctx) if jin_team(ctx) else None
    if walls(ctx):
        return (f"You work for the {ctx.LANE} lane. You may run and build anything in the repo, but these "
                "belong to other lanes and you never edit them: "
                + ", ".join(f"`{x}` ({n})" for n, x in _other_owned(ctx)) +
                f". A change one of them needs goes to {ctx.ORC} as a NOTE naming the file and what it needs; "
                "the lane that owns it makes it. A guard refuses edits there."
                + (f" Run tests through {route}." if route else ""))
    own = ", ".join(f"`{x}`" for x in [ctx.ZONE, *lane_rule(ctx).owns])
    if not ctx.MOOT:
        return (f"You work for the {ctx.LANE} lane, in zone {own}, and nowhere else. Edit, build and test "
                "only what is there" + _DOC_EXCEPTION + ". When other code needs a change, say so in your report (the lane sends "
                f"{ctx.ORC} a NOTE naming the file and what it needs): its own lane does that work. "
                "A guard refuses edits, builds and tests outside the zone. "
                + f"Run tests through `{route_for_tests(ctx)}`.")
    dirs = " or ".join(f"DIR={x}[/...]" for x in [ctx.ZONE, *lane_rule(ctx).owns])
    return (f"You work for the {ctx.LANE} lane, in zone {own}, and nowhere else. "
            f"Edit only files under {own}" + _DOC_EXCEPTION + ". Build and test only through your zone's targets "
            f"(make zone-test, make zone-test-one {dirs}"
            + (f"; any other test run through {route}). " if route else "). ") +
            "Other zones' code compiles as your dependencies; you never edit it, test it, run its "
            "tests or build it on its own. When other code needs a change or a re-test, say so in "
            f"your report (the lane sends {ctx.ORC} a NOTE naming the file and what it needs): its own "
            "lane does that work, and Nagatha's integration run tests the whole product. "
            "A guard refuses edits, builds and tests outside the zone.")


def _other_owned(ctx):
    """[(lane, path or glob)] that other lanes own: their zone folder and their `owns`."""
    return lane_rule(ctx).others()
