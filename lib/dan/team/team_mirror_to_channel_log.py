"""Team.mirror_to_channel_log, bound in the class body in team/team.py."""
from .append_channel_line import append_channel_line


def mirror_to_channel_log(self, channel, sender, kind, to, text):
    """Also append the message to v1's channel log, in v1's format: role files send sessions
    to General and the lane channels to look things up (seen in the smoke run: the orchestrator
    could not find a message that existed only in v2's store). No inbox files: v2 delivers."""
    data, team = self.data, self.team_json()
    if channel in team["lanes"]:
        path = data.workcrews / channel / "ledger/channel.log"
    elif channel in data.assistants:
        path = data.assistant_channels[channel]
    else:
        path = data.general
    append_channel_line(self.ports.files, self.ports.clock, path, sender, kind, to, text)
