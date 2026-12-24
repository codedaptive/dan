from __future__ import annotations

from dan.paths.env_name import env_name
from dan.paths.program_name import program_name
from dan.runtime.director_includes import director_includes
from dan.runtime.output import Output
from dan.runtime.roles_landing import land_cmd
from dan.runtime.trust import Trust
from dan.runtime.withheld_folders import withheld_folders

import shlex
import sys

from dan.ports.session import RuntimePorts, Session
from dan.runtime.init.plan import land_entries


def add_herdr_team(session: Session, manifest) -> list[str]:
    """List the team in the herdr plugin's teams.toml (docs/new-team.md step 11) through the loop's
    dan.plugin.add_team, with autostart off, and say whether it was added or already present. manifest is the
    path as init was given it, unresolved, since check-team looks for that text. When the loop has no writer (the
    module or the function is missing), return the line init prints after "still to run: " instead."""
    ports = session.ports
    try:
        register = ports.plugin_writer()
    except (ImportError, AttributeError):
        return [f"add {manifest} to ~/.config/herdr/plugins/config/codeteam.v2/teams.toml (loop has no writer yet)"]
    if register(manifest, autostart=False):
        Output.say_line(session, f"herdr plugin: added {manifest}")
    else:
        Output.say_line(session, f"herdr plugin: {manifest} already present")
    return []


def halt_new_team(session: Session, t, new: bool) -> None:
    """Start a new team halted (new-team.md step 11: check it and run one work order before team/HALTED goes). A rerun
    of init on an existing team writes nothing: unhalting is Bob's, so init only says whether the team is halted."""
    ports = session.ports
    path = t.home / "HALTED"
    if new:
        if not ports.files.exists(path):
            ports.files.write_text(path, f"{program_name('codeteam')} init halted this new team; "
                                   "only codeteam2 unhalt removes this file.\n")
        Output.say_line(session, f"halted: {path} (a new team starts halted)")
    elif ports.files.exists(path):
        Output.say_line(session, f"halted: {path}")
    else:
        Output.say_line(session, "not halted: left as it is (unhalting is Bob's)")


def install_catalog(session: Session, t) -> None:
    ports = session.ports
    bundle = ports.checkout / "agents-bundle"
    if not t.claude_source and ports.files.is_dir(bundle):
        Output.say_line(session, f"agents: from the bundle {bundle} (no claude_source); generate.py not run")
        return
    generator = ports.expand("~") / "dev_docs/simple-machines-docs/shared/agent_catalog/v4/generate.py"
    stem = t.manifest.stem
    run = f"run: python3 -I {generator} {stem} --install {t.root}"
    if not ports.files.exists(generator):
        sys.exit(f"step 8, agents: no catalog generator at {generator}; {run}")
    r = ports.proc.capture([ports.python, '-I', str(generator), stem, '--install', str(t.root)])
    if r.returncode != 0:
        last = next((l.strip() for l in reversed(f"{r.stdout}\n{r.stderr}".splitlines()) if l.strip()), "")
        sys.exit(f"step 8, agents: generate.py failed; {run} ({last})")
    Output.say_line(session, f"agents: generate.py {stem} --install {t.root}: done")


def make_designer_home(session: Session, t) -> None:
    """Make the home folder of each external designer that has none (new-team.md step 10: a designer from day one).
    A designer's seat starts in its home; other external assistants keep init's warning, since their homes are made
    by whoever runs them."""
    ports = session.ports
    for n, a in t.assistants.items():
        if a.get("role") != "designer" or t.managed(n):
            continue
        home = t.assistant_home(n)
        if not ports.files.exists(home):
            ports.files.ensure_folder(home)
            Output.say_line(session, f"assistant {n}: made its home {home}")


def run_check_team(ports: RuntimePorts, t) -> int:
    return ports.proc.run([ports.python, str(ports.checkout / 'bin' / 'codeteam-check-team'), str(t.manifest)], capture="inherit", stdin=None).returncode


def run_land_entries(session: Session, t) -> list[str]:
    ports = session.ports
    override = ports.env.get(env_name("CODETEAM_LAND"))
    command = [override, str(t.manifest)] if override else shlex.split(land_cmd(session, t))
    pending = []
    for verb in land_entries(t):
        argv = [*command, *verb]
        result = ports.proc.capture(argv)
        for line in result.stdout.splitlines():
            print(line, file=session.ports.stdout())
        if result.returncode == 0:
            continue
        if f"invalid choice: '{verb[0]}'" in result.stderr:
            pending.append(f"{land_cmd(session, t)} {' '.join(verb)}")
            continue
        message = (result.stderr or result.stdout).strip()
        sys.exit(f"{message}\n  from: {shlex.join(argv)} (exit {result.returncode})")
    return pending


def trust_step(session: Session, t, team) -> None:
    if t.m.get("trust", True):
        folders, approved, lines = director_includes(session.ports.files, t)
        for line in lines:
            Output.say_line(session, line)
        ok, _ = Trust.trust_folders(
            session, Trust.launch_dirs(session, t, team), includes=approved,
            withheld=withheld_folders(folders, approved),
        )
        Output.say_line(session, f"trusted {ok} launch folders in ~/.claude.json")
    else:
        Output.say_line(session, f"trust = false in {t.manifest}: skipped the ~/.claude.json trust step")
