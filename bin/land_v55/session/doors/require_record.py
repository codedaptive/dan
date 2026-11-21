from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def require_record(t, wt, lane):
    """TF1 (2026-10-25): with push_needs_record set, a push needs a green test record
    for exactly the tree it pushes. The lane's record for its tree before pulling
    exchange in does not count: after the merge, it re-runs the tests post-flight
    chose, on the merged tree, and that run's record is what lets the push through."""
    env = dict(host.os.environ, **{k: t.expand(v) for k, v in t.env.items()})
    r = host.subprocess.run([str(host.TOOL_DIR / "bin" / "zone-tool"), "covered"], cwd=wt, env=env,
                       capture_output=True, text=True)
    if r.returncode != 0:
        host.sys.exit(f"push-up refused: {(r.stdout or r.stderr).strip()}\n"
                 f"Run the tests post-flight chose on this tree (make zone-test-one DIR=<pkg> ...), "
                 f"then push again. A change with no tests to run: push-up {lane} ... --untested '<why>'.")
