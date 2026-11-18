"""The instant a record's time text names: transcript timestamps, store ts and channel-log times."""

from datetime import datetime, tzinfo


def when(text: str | None, local_tz: tzinfo) -> datetime | None:
    """Parse ISO time text to an aware datetime; naive text is taken in local_tz; unparseable text gives None."""
    if not isinstance(text, str):
        return None
    try:
        moment = datetime.fromisoformat(text)
    except ValueError:
        return None
    if moment.tzinfo is None:
        return moment.replace(tzinfo=local_tz)
    return moment
