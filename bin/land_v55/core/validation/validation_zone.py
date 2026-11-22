# validation_zone: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def validation_zone(team: Team, name: str) -> str:
    """The zone a failing validation test's finding goes to: a name that is a zone; X for `tests X (Y)`, a zone's test step; the
    orchestrator for the suite, the validation folder, and the repo folder steps `validation tests (<folder>)` and
    `integration tests (<folder>)`; else the zone the [land] test_owners map names (mapped_test_owner); else the zone
    owning the test's path (path_owner), the orchestrator on a tie or when no zone owns it. A name is also read as a
    dotted Python module name (pkg.mod.test_x as pkg/mod/test_x.py) only when is_module_name says it is one (every
    dot-separated part a Python identifier, the last not a file extension); the most specific entry holding either
    form decides. Any other name (a path, check.test.ts) is read as given (Orc ruling #6998)."""
    if name in team.zones:
        return name
    if match := re.fullmatch(r"tests (.+) \(.+\)", name):
        return match[1]
    if name == "suite" or name == team.c("validation_tests", "tests/validation") or name.startswith("validation tests (") \
            or name.startswith("integration tests ("):
        return "orc"
    if zone := mapped_test_owner(team, name):
        return zone
    paths = (name, name.replace(".", "/") + ".py") if is_module_name(name) else (name,)
    return path_owner(team, *paths) or "orc"
