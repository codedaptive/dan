from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def touches_test(team: Team, tree, name: str, files: list[str]) -> bool:
    """Whether a change of `files` reaches validation test `name`, by the Stage 2 reach (SPEC v5.5 Stage 7 step 5,
    creator #7311: a load failure is one no landing since its last pass touched). Documents never count. A changed
    file that is the test counts; a folder's test ("<group> tests (<folder>)") counts exactly when reaching_tests
    selects some or all of the folder, since the folder's zone (orc) would count any change; any other test's zone
    counts when the change reaches it, and orc, whose narrower reach is unknown, is reached by any change."""
    docs = tuple(team.c("docs_only_suffixes", [".md"]))
    changed = [f for f in files if not f.endswith(docs)]
    if not changed:
        return False
    if name in changed:
        return True
    if folder := host.re.fullmatch(r"(.+) tests \((.+)\)", name):
        return host.reaching_tests(tree, folder[2], files, docs) != []
    step = host.re.fullmatch(r"tests (.+) \(.+\)", name)
    zone = step[1] if step else host.validation_zone(team, name)
    return zone == "orc" or zone in host.reach(team, tree, files)
