from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def code_read_view(team: Team, paths: list[str]) -> tuple[object, list[str]]:
    """The team and paths zone_steps gets, and whose reach g7_commands adds to team's when g7_owner_zones gives None: team and paths themselves when
    no path is a code-read document, else a _DocsAsCode view of team and paths without the plain documents, in their
    order.
    share/codeteam_zone_steps.py, codeteam_reaching_tests.py and test_folders tell documents from code by suffix alone:
    with the suffixes off, a code-read document reaches its zone's tests the way code does, and leaving the plain
    documents out of the paths keeps them reaching nothing themselves. The suffixes off also keep every tracked
    document as a naming node in codeteam_reaching_tests._nodes, so a document that names a code-read document can
    pull in the scripts that name it: the view can reach more than code would, never less."""
    code_read = host.code_read_docs(team, paths)
    if not code_read:
        return team, paths
    docs = tuple(team.c("docs_only_suffixes", [".md"]))
    return _DocsAsCode(team), [path for path in paths if path in code_read or not path.endswith(docs)]


class _DocsAsCode:
    """team with no docs_only_suffixes; every other config key and attribute is team's."""

    def __init__(self, team: Team) -> None:
        self._team = team

    def c(self, key: str, default: object = None) -> object:
        return [] if key == "docs_only_suffixes" else self._team.c(key, default)

    def __getattr__(self, name: str) -> object:
        return getattr(self._team, name)
