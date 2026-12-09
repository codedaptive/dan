"""messages: the messages of the revisions in base..tip, for codeteam_jj.messages."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def messages(folder, base, tip, *, config=None, run=None) -> str:
    """Return the messages of the revisions in base..tip, newest first, as `git log --format=%B <base>..<tip>` prints
    them. A failing git raises JjError."""
    return host._git(["log", "--format=%B", f"{base}..{tip}"], folder, config, run).stdout
