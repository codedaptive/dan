"""The local time now, with its zone."""
import datetime as dt


def now():
    return dt.datetime.now().astimezone()
