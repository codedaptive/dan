from dan.team.tool_senders import TOOL_SENDERS
from dan.timefmt.stamp import Stamp, stamp


def for_creator(ports, team, a, kind: str, name: str, text: str) -> bool:
    recipient = name.strip().lower()
    if recipient not in (*TOOL_SENDERS, "creator"):
        return False
    if a.sender.lower() in TOOL_SENDERS and recipient in TOOL_SENDERS:
        return False
    if kind == "ANSWER" and recipient in TOOL_SENDERS and "creator" not in text.lower():
        if not any(n.lower() == a.sender.lower() and str(entry.get("role", "")).lower() == "designer"
                   for n, entry in team.data.assistants.items()):
            return False
    ports.files.ensure_folder(ports.inbox.parent)
    ports.files.append(ports.inbox, f"{stamp(ports.clock.now(), Stamp.MESSAGE)} | {a.sender} | {kind} | {' '.join(text.split())}\n")
    return True
