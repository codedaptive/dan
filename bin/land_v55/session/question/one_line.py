host: object  # set by bin/codeteam-question before this file runs: its globals, read at call time

__all__ = ('LIMITS', 'one_line')

LIMITS = {"problem": 400, "option": 200, "pick": 200}


def one_line(text, what):
    t = " ".join(str(text).split())
    if not t:
        host.die(f"{what} is empty")
    if "|" in t:
        host.die(f"{what} must not contain '|'")
    if len(t) > host.LIMITS[what]:
        host.die(f"{what} is {len(t)} characters; the limit is {host.LIMITS[what]}. Put the detail in a report and name it with --detail")
    return t
