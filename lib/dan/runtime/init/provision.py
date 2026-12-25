from __future__ import annotations

from dan.runtime.director_includes import director_includes
from dan.runtime.output import Output
from dan.runtime.roles_landing import land_cmd
from dan.runtime.trust import Trust

import json
import shlex
import sys

from dan.manifest.landing import landing
from dan.ports.session import RuntimePorts, Session
from dan.runtime.init.plan import land_entries


def add_docs_seat(ports: RuntimePorts, t, new) -> None:
    """For a new team with [land] enabled and no docs assistant, append one `[[assistants]]` entry whose agent is
    "docs", named by seat_name(manifest, "docs"), to the manifest and to t.assistants. Writes nothing when
    seat_name cannot be imported or refuses the manifest."""
    if not new or not landing(t) or any(a.get("agent") == "docs" for a in t.assistants.values()):
        return
    try:
        from dan.manifest.seats import seat_name
        name = seat_name(t.m, "docs")
    except (ImportError, ValueError):
        return
    ports.files.append(t.manifest, f'\n[[assistants]]\nname = {json.dumps(name)}\nagent = "docs"\ntier = "design"\n')
    t.assistants[name] = {"name": name, "agent": "docs", "tier": "design"}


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
            ports.files.write_text(path, "codeteam init halted this new team; only codeteam2's unhalt removes this file.\n")
        Output.say_line(session, f"halted: {path} (a new team starts halted)")
    elif ports.files.exists(path):
        Output.say_line(session, f"halted: {path}")
    else:
        Output.say_line(session, "not halted: left as it is (unhalting is Bob's)")


def install_catalog(session: Session, t) -> None:
    """Build and install the team's agents from the catalog (new-team.md step 8): generate.py <manifest stem> --install
    <worktree_root>, the generator whose install codeteam-check-team checks. Hand copies drift and miss fixes, so init
    runs the generator itself; a missing generator or a failed run stops init with the command to run. A manifest with
    no claude_source and an agents-bundle folder at the tool root neither runs nor needs the generator: it says so in one
    line and returns, and seed_claude_home installs the bundle (SPEC v5.5 section 24.6)."""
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
    """Run codeteam-check-team on the team's manifest (new-team.md step 11), its lines straight to the console, and
    return its exit code. Its FIX lines are what is left before unhalting; they never stop init."""
    return ports.proc.run([ports.python, str(ports.checkout / 'bin' / 'codeteam-check-team'), str(t.manifest)], capture="inherit", stdin=None).returncode


def run_land_entries(session: Session, t) -> list[str]:
    """Run each of land_entries(t) through codeteam-land, in order, passing land's output through, and return the
    commands init could not run yet (the lines it prints after "still to run: "). CODETEAM_LAND names a program run
    with the manifest in place of land_cmd(t), so tests touch no real launchd, repo hook or alpha host. A verb land
    refuses as unknown (land on main lacks it) is returned and init carries on; any other failure stops init with
    land's message and the command."""
    ports = session.ports
    override = ports.env.get("CODETEAM_LAND")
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
    """Trust the team's launch folders in ~/.claude.json and say how many, or say the step was skipped when the
    manifest sets trust = false."""
    if t.m.get("trust", True):
        approved, withheld, lines = director_includes(session.ports.files, t)
        for line in lines:
            Output.say_line(session, line)
        ok, _ = Trust.trust_folders(
            session, Trust.launch_dirs(session, t, team), includes=approved, withheld=withheld
        )
        Output.say_line(session, f"trusted {ok} launch folders in ~/.claude.json")
    else:
        Output.say_line(session, f"trust = false in {t.manifest}: skipped the ~/.claude.json trust step")
