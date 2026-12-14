from dan.manifest.seats import loop_seat_name as seat_name

from .ct2 import ct2
from .focused_team import focused_team


def cmd_say(ports, _):
    """Send the team a message from Bob: who to, what kind, what."""
    mf = focused_team(ports)
    if not mf:
        ports.out("No codeteam team for this workspace.")
        ports.clock.sleep(3)
        return
    team = ports.open_team(mf)
    names = [s.display for s in team.sessions()]
    ports.out(f"Message to team {team.product}. Sessions: {', '.join(names)}")
    to = ports.prompt("To (Enter: the orchestrator): ").strip() or seat_name(team.data.manifest, "orchestrator")
    kind = (ports.prompt("Type [REQUEST]: ").strip() or "REQUEST").upper()
    text = ports.prompt("Message: ").strip()
    if not text:
        ports.out("Nothing sent.")
        ports.clock.sleep(1.5)
        return
    ct2(ports, "say", mf, "general", "Bob", kind, to, text)
    ports.prompt("Sent. Enter closes.")
