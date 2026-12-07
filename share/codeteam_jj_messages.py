"""messages: the messages of the revisions in base..tip, for codeteam_jj.messages."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def messages(folder, base, tip, *, config, run=None) -> str:
    """Return the messages of the revisions in base..tip, newest first, as the reader prints them:
    `jj log -r <base>..<tip> --no-graph -T description`, or under history "ccwuji" `git log --format=%B <base>..<tip>`.
    A failing jj or git raises JjError."""
    if host.history() == "ccwuji":
        return host._git(["log", "--format=%B", f"{base}..{tip}"], folder, config, run).stdout
    host.require_version(folder, config=config, run=run)
    # --no-graph: without it jj prints its graph marks beside each message.
    return host._jj(["log", "-r", f"{base}..{tip}", "--no-graph", "-T", "description"], folder, config, run).stdout
