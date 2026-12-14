"""The command on PATH that runs a file's parsers."""
from pathlib import PurePosixPath

# Which command runs a package's parsers, so a lane moving parser code inside its package keeps the names.
# Longest prefix first: land_v55/session is codeteam's, the rest of land_v55 is codeteam-land's, and codeteam2
# hands its `deck` verb to deck_app.py's own parser (cli.py main's first line).
RUNNERS = (
    ("bin/land_v55/session/", "codeteam"),
    ("bin/land_v55/", "codeteam-land"),
    ("v2/codeteam2/deck_app.py", "codeteam2 deck"),
    ("v2/codeteam2/", "codeteam2"),
)


def command_name(rel: str) -> str:
    """A file directly in a bin/ folder is its own name; a file of a RUNNERS package is that runner; any other
    file is its repo path (a script run as `python3 <path>`)."""
    path = PurePosixPath(rel)
    if path.parent.name == "bin":
        return path.name
    return next((name for prefix, name in RUNNERS if rel.startswith(prefix)), rel)
