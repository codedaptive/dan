import datetime as dt

from . import constants


def for_creator(a, kind, name, text):
    """A message to `codeteam` or `creator` that is meant for codeteam's builder (the creator): every kind, except an
    ANSWER to `codeteam` that is a reply to the patrol. It goes to one inbox file and a notice for Bob (2026-11-08:
    Orc-Codeteam sent the creator 25 messages that reached no one; D496, 2026-11-15: 35 ANSWERs addressed to
    `creator` were still dropped as patrol replies). codeteam's own mail to `codeteam` is not taken; its mail to
    `creator` is. True when it was taken."""
    recipient = name.strip().lower()
    if recipient not in ("codeteam", "creator") or (a.sender.lower() == "codeteam" and recipient == "codeteam"):
        return False
    if (kind == "ANSWER" and name.strip().lower() == "codeteam" and not a.sender.startswith("Designer-")
            and "creator" not in text.lower()):
        return False                # an answer to a patrol line or an idle check: recorded as before
    constants.CREATOR_INBOX.parent.mkdir(parents=True, exist_ok=True)
    with open(constants.CREATOR_INBOX, "a") as f:
        f.write(f"{dt.datetime.now().strftime('%Y-%m-%d %H:%M')} | {a.sender} | {kind} | {' '.join(text.split())}\n")
    return True
