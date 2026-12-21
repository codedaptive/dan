import sys

from dan.manifest import reader
from dan.ports.session import Session
from dan.runtime.git import branch_exists
from dan.runtime.init.write_manifest_keys import write_manifest_keys
from dan.runtime.output import Output
from dan.runtime.worktrees import Worktrees


def _fill_answers(session: Session, t, record: dict) -> None:
    branches = {key: record["branches"][key] for key in ("candidate", "main")
                if key not in t.m.get("branches", {})}
    top = {}
    remote = record.get("mirror_remote")
    if "mirror_remote" not in t.m and remote not in (None, "origin"):
        top["mirror_remote"] = remote
    if not branches and not top:
        return
    for key, value in (branches | top).items():
        Output.say_line(session, f"{key} = {value}")
    files = session.ports.files
    write_manifest_keys(files, t.manifest, top=top, branches=branches)
    t.m = reader.loads(files.read_text(t.manifest))


def branch_step(session: Session, t, team: dict, new: bool) -> None:
    if not new:
        return
    try:
        record = session.install_record()
    except ValueError as error:
        sys.exit(str(error))
    if not record["exists"]:
        Output.say_line(session, "codeteam install has not been run; init takes the default answers.")
    _fill_answers(session, t, record)
    names = t.m["branches"]
    for name in dict.fromkeys((t.base, names["candidate"], names["main"])):
        if not branch_exists(session.ports, t.repo, name):
            Worktrees.ensure_branch(session, t, team, name, "HEAD")
    Output.say_line(session, f"{names['candidate']} and {names['main']} are unguarded until "
                             "ccwuji takes a protected-branch list.")
