"""The pinned top (header and fleet), alerts and key line fitted to a fixed height."""
from ._alerts import _alerts

# Leave space for the dashboard when a fixed-height screen has many alerts.
ALERT_ROWS = 6


def _pinned(header, fleet, alerts, keys, height, width):
    """Shorten alerts, fleet cell groups, then the legend; keep header and keys down to two rows."""
    if height < 2:
        return header[:height], [], []
    alert_room = height - len(header) - len(fleet) - 1
    bottom = _alerts(alerts, width, min(ALERT_ROWS, alert_room - 2)) if alert_room >= 2 else []
    while len(header) + len(fleet) + 1 > height and len(fleet) > 2:
        fleet = fleet[:-4] + fleet[-1:]
    if len(header) + len(fleet) + 1 > height:
        fleet = []
    if len(header) + len(fleet) + 1 > height:
        header = header[:1]
    return header + fleet, bottom, [keys]
