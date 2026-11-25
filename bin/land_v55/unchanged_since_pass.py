from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def unchanged_since_pass(team: Team, rows: list[dict], C: str) -> str | None:
    """The last passing validation commit P when nothing from P to C needs a validation run, else None (SPEC v5.5
    Stage 7 step 1, creator #7311: no run without product or validation-test changes). Product code is any file that
    is neither a document nor a test file; a validation test is a file in a validation folder or under the team's
    validation_tests. A document changes nothing a validation run checks; a test outside the validation folders was
    run before it landed (a zone ZUT or ZIT at its gate, a RIT at G7). None too when there is no passing run or git
    cannot say what changed."""
    P = next((row["commit"] for row in reversed(rows) if row["commit"] != C and host.stage6_passed(rows, row["commit"])),
             None)
    if P is None or (files := host.changed_since(team, P, C)) is None:
        return None
    docs = tuple(team.c("docs_only_suffixes", [".md"]))
    globs = team.c("test_globs", [])
    validation = team.c("validation_tests", "tests/validation").strip("/") + "/"
    for f in files:
        if host.folder_kind(f) == "validation" or f.startswith(validation):
            return None
        if not f.endswith(docs) and not host.is_test_file(f, globs):
            return None
    return P
