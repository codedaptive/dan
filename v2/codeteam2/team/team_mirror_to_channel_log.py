"""Team.mirror_to_channel_log, bound in the class body in team/team.py."""
import datetime as dt


def mirror_to_channel_log(self, channel, sender, kind, to, text):
    """Also append the message to v1's channel log, in v1's format: role files send sessions
    to General and the lane channels to look things up (seen in the smoke run: the orchestrator
    could not find a message that existed only in v2's store). No inbox files: v2 delivers."""
    t, team = self.t, self.team_json()
    if channel in team["lanes"]:
        path = t.lane_channel(channel)
    elif channel in t.assistants:
        path = t.assistant_channel(channel)
    else:
        path = t.general
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        f.write(f"{dt.datetime.now():%Y-%m-%d %H:%M} | {sender} | {kind} {to} | {' '.join(text.split())}\n")
