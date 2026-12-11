from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def changed_paths(wt, tgt) -> list[str]:
    """Every path the lane's work changes against `tgt`: what HEAD differs by from the merge base.
    --no-renames: a rename is listed as its deletion and its addition, so both names are checked.
    -z: the names exactly as git records them (no quoting, no stripping). Fails closed: a push whose
    paths cannot be listed is refused, never let through unchecked."""
    mb = host.git(wt, "merge-base", tgt, "HEAD", check=False)
    base = mb.stdout.strip()
    if mb.returncode or not base:
        host.sys.exit(f"push-up refused: could not list the changed paths (git merge-base {tgt} HEAD failed in {wt}). Nothing was pushed.")
    r = host.git(wt, "diff", "--no-renames", "--no-ext-diff", "--no-relative", "--name-only", "-z", base, "HEAD", check=False)
    if r.returncode:
        host.sys.exit(f"push-up refused: could not list the changed paths (git diff {base} HEAD failed in {wt}). Nothing was pushed.")
    return [p for p in r.stdout.split("\0") if p]
