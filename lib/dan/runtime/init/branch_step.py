import sys

from dan.manifest import reader
from dan.model.without_credentials import without_credentials
from dan.paths.program_name import program_name
from dan.ports.session import Session
from dan.runtime.git import branch_exists
from dan.runtime.init.ask_answers import _mirror_value, ask_answers
from dan.runtime.init.write_manifest_keys import write_manifest_keys
from dan.runtime.output import Output
from dan.runtime.worktrees import Worktrees


def _default_answers(session: Session, missing: list[str], record: dict) -> tuple[dict, dict]:
    remote = _mirror_value(record.get("mirror_remote"))
    branches = {key: record["branches"][key] for key in missing if key != "mirror_remote"}
    top = {"mirror_remote": remote} if remote and "mirror_remote" in missing else {}
    for key, value in branches.items():
        Output.say_line(session, f"{key} = {value}")
    if "mirror_remote" in missing:
        Output.say_line(session, f"mirror_remote = {without_credentials(remote or 'private mirror')}")
    return branches, top


def _fill_answers(session: Session, t, record: dict) -> None:
    missing = [key for key in ("candidate", "main")
               if not str(t.m.get("branches", {}).get(key, "")).strip()]
    if "mirror_remote" not in t.m:
        missing.append("mirror_remote")
    if not missing:
        return
    if record["exists"] and session.ports.is_terminal():
        branches, top = ask_answers(session, missing, record)
    else:
        branches, top = _default_answers(session, missing, record)
    if not branches and not top:
        return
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
        Output.say_line(session, f"{program_name('codeteam-install')} has not been run; init takes the default answers.")
    _fill_answers(session, t, record)
    names = t.m["branches"]
    for name in dict.fromkeys((t.base, names["candidate"], names["main"])):
        if not branch_exists(session.ports, t.repo, name):
            Worktrees.ensure_branch(session, t, team, name, "HEAD")
    Output.say_line(session, f"{names['candidate']} and {names['main']} are unguarded until "
                             "ccwuji takes a protected-branch list.")
