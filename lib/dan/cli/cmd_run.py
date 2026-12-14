from .logger import logger


def cmd_run(ports, team, rt, a):
    rt.log = logger(ports, team)
    rt.run(once=a.once)
