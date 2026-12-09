"""widen_for_run: add paths to a ccwuji folder's checkout for a test run, for codeteam_jj.widen_for_run."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def widen_for_run(folder, paths, *, config, run=None) -> tuple:
    """Run `ccwuji folder widen <folder> <path>...` (actor codeteam-land) and return the sparse paths the folder's
    checkout gained by it, in sparse_list's order; () when it gained none or already held ".", the whole tree.

    The widening is for a run, not a need: it records nothing on the request (never `ccwuji need`), and narrow_folder
    takes it back. A ccwuji refusal raises JjError with ccwuji's answer on `answer` (codeteam_ccwuji). Under history
    "jj" it raises JjError before any process starts."""
    if host.history() != "ccwuji":
        raise host.JjError("widen_for_run: only under history \"ccwuji\"")
    before = set(host.sparse_list(folder, config=config, run=run))
    host.codeteam_ccwuji(["folder", "widen", str(folder), *paths], folder, config=config, run=run)
    return tuple(path for path in host.sparse_list(folder, config=config, run=run)
                 if "." not in before and path not in before)
