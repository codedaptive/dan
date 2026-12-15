# Bob, 2026-11-13 (creator #4152): a work order whose every changed file differs from its base only in comments lands
# as docs-only does: no compile, no tests, no recheck; Kong still reviews it and validation still runs. Detected from
# the files, never from a flag. Comments a tool reads stay code, as Bob's request named them: Rust doc comments
# holding a code block (doc tests), Swift doc comments with a compiled snippet (@Snippet; Swift compiles no other
# block in a doc comment, so a ``` fence there is prose: D529), Python docstrings (strings) and the directive comments
# that python_code and c_family_code keep. A file in a language with no rule here is never
# comment-only: it counts as code.


def no_build_label(kind: str) -> str:
    return f"{kind}: no build, no tests"


def moves_label(moves: list[dict]) -> str:
    """A test-move landing's label (D576): where its moved tests next run."""
    if any(move["group"] == "integration" for move in moves):
        return "test-move: no build; the moved tests run in the integration step"
    return "test-move: no build; the moved tests run at Stage 6"


def member_label(rec: dict, kind: str) -> str:
    """The no-build label on one member's record in a set that skipped its build."""
    if kind == "test-move":
        return moves_label(rec["moved_tests"])
    return no_build_label(kind if kind == "comment-only" else "docs-only")


def set_label(members: list[tuple[dict, str | None]]) -> str | bool:
    """A set's label: False when any member builds, since a member built with the others says nothing (D412);
    else test-move's when any member moved tests (D576), comment-only's when any member is, else docs-only's."""
    kinds = [kind for _, kind in members]
    if not all(kinds):
        return False
    if "test-move" in kinds:
        return moves_label([move for rec, _ in members for move in rec.get("moved_tests", [])])
    return no_build_label("comment-only" if "comment-only" in kinds else "docs-only")
