"""Runtime.__init__: a team's runtime with its herdr, store and transport."""
from ..herdr import Herdr
from ..store import Store
from dan.team.team import Team
from ..transport import PromptTransport


def __init__(self, team: Team, log=print, herdr=None, store=None, transport=None):
    """herdr, store and transport can be passed in (tests use fakes); by default they are
    herdr's CLI, the team's SQLite store, and prompts typed through herdr."""
    self.team = team
    self.log = log
    self.herdr = herdr or Herdr(team.herdr_session)
    self.store = store or Store(team.dir / "messages.db", team.dir / "messages.log")
    self.transport = transport or PromptTransport(self.herdr)
    self.obs_at = 0.0
    self.waited = 0
    # Sessions this loop has observed at least once. A session's first tick in this process releases its
    # held mail (a loop start is a change), whether or not the state file remembers an earlier status.
    self.seen = set()
    # cli/main.py sets this to cli's for_creator (the scheduler may not import cli); an attribute, not an argument,
    # because tests patch cli.Runtime with `lambda team, log:` (test_cmd_status.py, test_cmd_restart_when_safe.py).
    self.creator_sender = None
