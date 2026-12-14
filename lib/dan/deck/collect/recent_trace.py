"""recent_trace: the names of the last tool calls in transcript records."""
from .recent_tools import recent_tools


def recent_trace(records, n=12):
    """The names of the last n tools the assistant records called, oldest first. The default 12 bounds the
    focus box's one-line trace while keeping recent activity visible."""
    return [call["name"] for call in recent_tools(records, n)]
