from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.designer_seat import designer_seat
from dan.hooks.zone_guard.docs_seat import docs_seat
from dan.hooks.zone_guard.manifest_table import manifest_table
from dan.hooks.zone_guard.may_name_interface import may_name_interface
from dan.hooks.zone_guard.refuse_unplaced_interface import refuse_unplaced_interface
from dan.hooks.zone_guard.word_readings import word_readings


def workshop_word_paths(ctx, word: str, cwd: str | None, *, git: bool, destructive: bool,
                        line: str | None = None) -> list[str]:
    paths = []
    for part, known, result in word_readings(ctx, word, cwd, git=git, line=line):
        if isinstance(result, list):
            paths.extend(result)
            if not result and not git:
                refuse_unplaced_interface(ctx, known)
            continue
        capped = isinstance(result, str)
        _refuse_interface(ctx, part, known if capped else known or part, cwd)
        if destructive or capped:
            _refuse_unresolved(ctx, part)
    return paths


def _refuse_interface(ctx, word, known, cwd):
    if cwd is not None:
        refuse_unplaced_interface(ctx, word)
    elif known is None or may_name_interface(known):
        refuse_unplaced_interface(ctx, word, may_name=True)


def _refuse_unresolved(ctx, word):
    if "workshop_files" in manifest_table(ctx) and not designer_seat(ctx) and not docs_seat(ctx):
        deny(f"{PKG_ROUTE}cannot resolve {word!r} to rule out workshop files; send the change to the designer")
