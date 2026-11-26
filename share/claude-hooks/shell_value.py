"""The value of one shell word once its variables are expanded, or None when the guard cannot know it; part_folders.py,
git_folder.py, git_globals.py, tar_targets.py, harness_guard/ and zone_guard/expand_target.py use it."""
import sys
from string import Template

sys.dont_write_bytecode = True          # no __pycache__ beside the hooks in production's checkout


def shell_value(word, variables):
    """`word` with each $NAME and ${NAME} that the mapping `variables` holds replaced by its value; None when what is
    left still holds `$` or a backtick: a name `variables` does not hold, `$(...)`, `${X:-y}`, `$1`, a command in
    backticks. The zone guard's words have lost their quotes (zone_guard/tokens.py), so a single-quoted `$X`, which the shell keeps
    as written, is expanded there too; the harness guard has it protected as a stand-in first (quoted_literal.py). It is decided on the word as expanded, before any `..` in it is normalised, so
    `$X/..` stays unknown. Given no variables, it says whether a word the caller has already expanded is known."""
    value = Template(word).safe_substitute(variables)
    return None if "$" in value or "`" in value else value
