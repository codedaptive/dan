"""The age of the oldest undelivered message in a mail reading."""
from ._num import _num


def _mail_age(mail):
    # Missing broadcast counts identify snapshots whose ages still cover every undelivered message.
    if _num(mail.get("broadcasts")) is None:
        return mail.get("oldest_waiting_s")
    return mail.get("oldest_mail_s", mail.get("oldest_waiting_s"))
