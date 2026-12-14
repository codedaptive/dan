from dan.timefmt.stamp import Stamp, stamp


def for_creator(ports, team, a, kind: str, name: str, text: str) -> bool:
    """A message to `codeteam` or `creator` that is meant for codeteam's builder (the creator): every kind, except an
    ANSWER to `codeteam` that is a reply to the patrol. It goes to one inbox file and a notice for Bob (2026-11-08:
    Orc-Codeteam sent the creator 25 messages that reached no one; 2026-11-15: 35 ANSWERs addressed to
    `creator` were still dropped as patrol replies). codeteam's own mail to `codeteam` is not taken; its mail to
    `creator` is. True when it was taken."""
    recipient = name.strip().lower()
    if recipient not in ("codeteam", "creator") or (a.sender.lower() == "codeteam" and recipient == "codeteam"):
        return False
    if kind == "ANSWER" and recipient == "codeteam" and "creator" not in text.lower():
        if not any(n.lower() == a.sender.lower() and str(entry.get("role", "")).lower() == "designer"
                   for n, entry in team.data.assistants.items()):
            return False
    ports.files.ensure_folder(ports.inbox.parent)
    ports.files.append(ports.inbox, f"{stamp(ports.clock.now(), Stamp.MESSAGE)} | {a.sender} | {kind} | {' '.join(text.split())}\n")
    return True
