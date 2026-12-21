import sys

from dan.ports.session import Session
from dan.runtime.git import branch_exists, head_branch
from dan.runtime.init.plan import detached_on_base


def discovery_ref(session: Session, t, v55: object, new: bool) -> str:
    current = head_branch(session.ports, t.repo)
    if current == t.base:
        return t.base
    if new and not branch_exists(session.ports, t.repo, t.base):
        return "HEAD"
    if v55 and detached_on_base(session.ports, t):
        return t.base
    sys.exit(f"{t.repo} must be the checkout of {t.base}; it is on '{current or 'no branch'}'")
