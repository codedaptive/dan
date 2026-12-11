from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def unregister_codegraph(scopes, dry_run=False):
    """Unregister from CodeGraph every registered root that is, or lies under, one of the folders in scopes.
    The roots come from `project list --json` and each is removed exactly as listed, never a scope path blindly:
    CodeGraph resolves an unindexed path up to an indexed ancestor, so a blind remove could unregister a parent
    project. `project remove` does that resolution too, so a listed root with no index of its own under a
    registered, indexed folder outside the scopes would still unregister that folder; no team layout today puts a
    team's worktrees under one. Paths are compared resolved, since macOS /tmp and /var are symlinks. `project remove` deletes
    nothing on disk. With dry_run the list (read only) says what would go. Best effort: with no CLI, a CLI that
    cannot be started, a list that fails or is not JSON, or a failed remove, teardown carries on with a warning."""
    exe = host._codegraph_exe()
    if not exe:
        host.warn("CodeGraph: roots not unregistered (no codegraph on PATH)")
        return
    env = dict(host.os.environ, DO_NOT_TRACK="1")

    def run(*args):
        try:
            r = host.subprocess.run([exe, "project", *args], capture_output=True, text=True, env=env)
        except OSError as e:
            host.warn(f"CodeGraph: codegraph could not be started: {e}")
            return None
        if r.returncode:
            host.warn(f"CodeGraph: codegraph project {args[0]} failed: {(r.stderr or r.stdout).strip()}")
            return None
        return r

    listed = run("list", "--json")
    if not listed:
        return
    try:
        entries = host.json.loads(listed.stdout)
    except ValueError:
        host.warn("CodeGraph: codegraph project list --json did not print JSON; roots not unregistered")
        return
    folders = [host.Path(s).resolve() for s in scopes]
    for root in [e["root"] for e in entries if isinstance(e, dict) and "root" in e]:
        if not any(host.Path(root).resolve().is_relative_to(f) for f in folders):
            continue
        if dry_run:
            host.say_line(f"would unregister {root} from CodeGraph")
        elif run("remove", root):
            host.say_line(f"CodeGraph: unregistered {root}")
