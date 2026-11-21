host: object  # set by bin/codeteam-rt before this file runs: its globals, read at call time


def mail_dirs(mail):
    m = host.Path(mail)
    return m / "inbox", m / "outbox", m / "done"
