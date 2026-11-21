import datetime as dt


def now():
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")
