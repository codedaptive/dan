from .logger import logger


def cmd_run(team, rt, a):
    rt.log = logger(team)
    rt.run(once=a.once)
