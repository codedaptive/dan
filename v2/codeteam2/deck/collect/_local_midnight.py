"""_local_midnight: the epoch of the local midnight that starts the day of now."""
import datetime as dt


def _local_midnight(now):
    return dt.datetime.fromtimestamp(now).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
