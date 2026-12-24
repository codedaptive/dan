"""The launchd labels of the build-queue runners that serve one checkout's queue."""

from pathlib import Path

from dan.buildq.dependencies import LAUNCH_ENV
from dan.model.errors import ProcessError
from dan.paths.env_name import env_name
from dan.paths.queue import queue_path


def buildq_labels(root: Path, qdir: Path, agents: Path, *, files, expand) -> list[str]:
    """The Label of every launchd plist in agents, in name order, that runs root's bin/codeteam-buildq on qdir; root
    is the checkout root. Its queue is EnvironmentVariables' CODETEAM_QUEUE_DIR with ~ expanded, else the runner's
    own default, root's run/queue (lib/dan/buildq/runner/main.py), so a runner of the same program on another queue is
    left alone. A plist that cannot be read, that plistlib rejects (InvalidFileException, ValueError or ExpatError),
    is not a dict, or has no Label, is skipped."""
    import plistlib
    from xml.parsers.expat import ExpatError

    program = str(root / "bin" / "codeteam-buildq")
    want = files.resolve(qdir)
    labels = []
    for path in sorted(files.glob(agents, "*.plist")):
        try:
            plist = plistlib.loads(files.read_bytes(path))
        except (OSError, plistlib.InvalidFileException, ValueError, ExpatError):
            continue
        if not isinstance(plist, dict) or program not in [str(a) for a in plist.get("ProgramArguments", [])]:
            continue
        queue = queue_path(plist.get("EnvironmentVariables", {}), expand, lambda: root)
        if files.resolve(queue) == want and plist.get("Label"):
            labels.append(plist["Label"])
    return labels


def start_runner(ports, q: Path, agents: "Path | None" = None) -> "str | None":
    """Ask launchd to kickstart the installed job that serves q, outside the client's process tree, so a tree kill
    does not take the runner and its jobs with it. The job's label comes from the plists in agents (default
    ~/Library/LaunchAgents) that run this checkout's bin/codeteam-buildq on q.
    CODETEAM_BUILDQ_LAUNCH, when set, is run instead of launchctl for any queue, including scratch queues.
    Return None if the command succeeds, or the reason it failed."""
    agents = agents or ports.home / "Library" / "LaunchAgents"
    launch = str(ports.expand(value)) if (value := ports.env.get(LAUNCH_ENV)) else None
    # .runner.lock lets at most one runner serve q, so the first label is safe; refusing would leave q with no runner.
    label = next(iter(buildq_labels(ports.root, q, agents, files=ports.files, expand=ports.expand)), None)
    if not label and not launch:
        return (f"cannot start a runner for {q}: no installed launchd job in {agents} serves it; "
                f"set {LAUNCH_ENV} to start a runner for this queue")
    argv = [launch or "/bin/launchctl", "kickstart"] + ([f"gui/{ports.uid}/{label}"] if label else [])
    try:
        env = {**ports.env, env_name("CODETEAM_QUEUE_DIR"): str(q)}
        if launch:
            r = ports.proc.run(argv, cwd="/", new_session=True, env=env)
        else:
            r = ports.launchd.start_queue(label, env)
    except (OSError, ProcessError) as e:
        return f"cannot start the runner: {e}"
    out = (r.error_text() or r.text() or "").strip()
    if r.returncode == 0:
        return None
    if label and (r.returncode == 113 or "Could not find service" in (r.text() or "") + (r.error_text() or "")):
        plist = agents / f"{label}.plist"
        return (f"build-queue runner job {label} ({plist}) is not loaded in launchd "
                f"({' '.join(argv)}: exit {r.returncode}: {out}); Bob installs it: "
                f"launchctl bootstrap gui/{ports.uid} {plist}")
    return f"cannot start the runner: {' '.join(argv)} exited {r.returncode}: {out}"
