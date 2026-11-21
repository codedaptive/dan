from .ct2 import ct2
from .focused_agent import focused_agent
from .focused_team import focused_team
from .notify import notify


def _session_cmd(verb, a):
    mf, agent = focused_team(), focused_agent()
    if not mf or not agent:
        notify("codeteam", f"{verb}: focus a codeteam session's pane first")
        return
    r = ct2(verb, mf, agent, capture=True)
    notify(f"codeteam {verb}", ((r.stdout or r.stderr).strip() or "done")[-300:])


def cmd_sleep(a):
    _session_cmd("sleep", a)
