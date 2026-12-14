"""Runtime.message_text: the prompt for one runtime command or for a session's waiting messages."""
from dan.model.mail import RUNTIME
from dan.model.team import Session
from dan.team.constants import CODETEAM2
from dan.transcripts.prompts import prompt_header


def message_text(self, s: Session, msgs):
    """The prompt for one runtime command (typed as is) or for one or more messages."""
    if isinstance(msgs, dict) or hasattr(msgs, "keys"):
        msgs = [msgs]
    if msgs[0]["kind"] == RUNTIME:
        return msgs[0]["body"]
    senders = {m["sender"] for m in msgs}
    to = senders.pop() if len(senders) == 1 else "<to>"
    say = f"{CODETEAM2} say {self.team.manifest} general {s.display} ANSWER {to}"
    parts = [f"{prompt_header(m)}\n{m['body']}" for m in msgs]
    head = "[codeteam] " + ("" if len(msgs) == 1 else f"{len(msgs)} messages for you, oldest first:\n\n")
    return head + "\n\n".join(parts) + f"\n(Reply or report with: {say} \"<text>\")"
