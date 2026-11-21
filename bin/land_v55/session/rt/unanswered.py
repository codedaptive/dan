host: object  # set by bin/codeteam-rt before this file runs: its globals, read at call time


def unanswered(mail):
    inbox, outbox, _ = host.mail_dirs(mail)
    if not inbox.is_dir():
        return []
    return sorted(f.name for f in inbox.glob("*.md") if not (outbox / f.name).exists())
